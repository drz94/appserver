"""Сохранение связей изделий: состав прибора и входимость компонента."""
from core_editor.exceptions import ConflictError, ValidationError
from passport_manager.models import ComponentTemplate, DeviceTemplate, DeviceTemplateComponent
from production.models import AssemblyHistory, ComponentInstance, DeviceInstance
from production.services import errors_messages as MSG

INSTALLED = AssemblyHistory.STATUS_INSTALLED
VALID_STATUSES = {INSTALLED, AssemblyHistory.STATUS_REMOVED}
STATUS_LABELS = dict(AssemblyHistory.STATUS_CHOICES)


def _parse_rows(raw_rows, kinds, force_kind=None):
    """[(kind, id, status)] с проверкой дублей (kind, id, status)."""
    parsed, seen = [], set()
    for r in raw_rows or []:
        if not isinstance(r, dict):
            continue
        kind = force_kind or r.get("kind")
        rid = str(r.get("id") or "").strip()
        if kind not in kinds or not rid.isdigit():
            continue
        rid = int(rid)
        st = r.get("status") if r.get("status") in VALID_STATUSES else INSTALLED
        if (kind, rid, st) in seen:
            raise ValidationError(MSG.duplicate_pair(
                r.get("label") or f"ID {rid}", STATUS_LABELS.get(st, st)))
        seen.add((kind, rid, st))
        parsed.append((kind, rid, st))
    return parsed


def _installed_elsewhere(ids, relation, obj):
    return (
        AssemblyHistory.objects
        .filter(**{f"{relation}_id__in": ids}, status=INSTALLED)
        .exclude(device_id=obj.id)
        .select_related("device__template", f"{relation}__template")
        .first()
    )

def save_device_composition(obj, raw_rows):
    """Полностью перезаписывает состав прибора (компоненты + входящие приборы)."""
    links = _parse_rows(raw_rows, kinds={"component", "device"})
    comp_qty = {l.component_id: l.qty for l in obj.template.template_component_links.all()}
    sub_qty = {l.subdevice_id: l.qty for l in obj.template.subdevice_links.all()}

    comp_map = {c.id: c for c in ComponentInstance.objects
                .select_related("template").filter(id__in=[i for k, i, _ in links if k == "component"])}
    dev_map = {d.id: d for d in DeviceInstance.objects
               .select_related("template").filter(id__in=[i for k, i, _ in links if k == "device"])}

    installed_counts = {}
    for kind, item_id, st in links:
        item = comp_map.get(item_id) if kind == "component" else dev_map.get(item_id)
        if item is None:
            raise ValidationError(MSG.item_not_in_db(kind, item_id))
        limit = (comp_qty if kind == "component" else sub_qty).get(item.template_id)
        if limit is None:
            raise ValidationError(MSG.not_in_composition(
                item.template.short_name or item.template.designation, item.serial_number))
        if kind == "device" and item_id == obj.id:
            raise ValidationError(MSG.SELF_INSTALL)
        if st == INSTALLED:
            key = (kind, item.template_id)
            installed_counts[key] = installed_counts.get(key, 0) + 1

    for (kind, tpl_id), count in installed_counts.items():
        limit = (comp_qty if kind == "component" else sub_qty).get(tpl_id)
        if limit is not None and count > limit:
            tpl_cls = ComponentTemplate if kind == "component" else DeviceTemplate
            tpl = tpl_cls.objects.filter(id=tpl_id).first()
            raise ValidationError(MSG.qty_exceeded(
                limit, (tpl.short_name or tpl.designation) if tpl else f"#{tpl_id}", count))

    for kind, relation in (("component", "component"), ("device", "subdevice")):
        ids = [i for k, i, st in links if k == kind and st == INSTALLED]
        if not ids:
            continue
        conflict = _installed_elsewhere(ids, relation, obj)
        if conflict:
            item = getattr(conflict, relation)   # component ИЛИ subdevice
            tpl = conflict.device.template
            raise ConflictError(MSG.already_installed(
                kind,
                item.serial_number,
                tpl.short_name or tpl.designation,
                conflict.device.serial_number,
            ))

    obj.component_links.all().delete()
    AssemblyHistory.objects.bulk_create([
        AssemblyHistory(device=obj,
                        component_id=i if k == "component" else None,
                        subdevice_id=i if k == "device" else None,
                        status=st)
        for k, i, st in links
    ])


def save_component_membership(obj, raw_rows):
    """Перезаписывает входимость компонента, проверяя слоты целевых приборов."""
    links = _parse_rows(raw_rows, kinds={"device"}, force_kind="device")
    allowed_qty = {l.device_id: l.qty
                   for l in DeviceTemplateComponent.objects.filter(component=obj.template)}
    dev_map = {d.id: d for d in DeviceInstance.objects
               .select_related("template").filter(id__in=[i for _, i, _ in links])}
    tpl_name = obj.template.short_name or obj.template.designation

    installed_dev_ids = []
    for _, dev_id, st in links:
        dev = dev_map.get(dev_id)
        if not dev:
            raise ValidationError(MSG.device_not_found(dev_id))
        if dev.template_id not in allowed_qty:
            raise ValidationError(MSG.NOT_IN_TEMPLATE)
        if st != INSTALLED:
            continue
        installed_dev_ids.append(dev_id)
        limit = allowed_qty[dev.template_id]
        busy = (AssemblyHistory.objects
                .filter(device_id=dev_id, component__template_id=obj.template_id, status=INSTALLED)
                .exclude(component_id=obj.id)
                .count())
        if busy + 1 > limit:
            raise ConflictError(MSG.slot_busy(dev, tpl_name, busy, limit))

    if len(installed_dev_ids) > 1:
        raise ValidationError(MSG.MULTI_INSTALL)

    obj.device_links.all().delete()
    AssemblyHistory.objects.bulk_create([
        AssemblyHistory(device_id=dev_id, component=obj, status=st)
        for _, dev_id, st in links
    ])
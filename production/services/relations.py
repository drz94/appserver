"""Связи изделий: схемы, чтение состава/входимости и сохранение с проверками.

Здесь живут все правила состава:
  • дубль (kind, id, status) в одной таблице запрещён;
  • тип изделия должен входить в состав прибора по шаблону;
  • установленных экземпляров одного типа не больше qty шаблона;
  • экземпляр «Установлен» не может числиться в другом приборе;
  • при сохранении входимости компонента проверяются слоты целевого прибора
    (кросс-редактирование: прибор ↔ компонент).

Имена шаблонов берутся из модели: tpl.display_name
(passport_manager.models.TemplateNaming), а не из хелпера.
"""
from typing import Any, Dict, List

from core_editor.exceptions import ConflictError, ValidationError
from core_editor.relations import attach_parent_category, composition_relation_schema
from core_editor.utils import clean_str
from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
)
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
)
from production.models import AssemblyHistory, ComponentInstance, DeviceInstance
from production.services import errors_messages as MSG

# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------
# Состав прибора смешанный: категории/подкатегории компонентов И приборов
COMPOSITION_CATEGORY_CHOICES_ALL = DEVICE_CATEGORY_CHOICES + COMPONENT_CATEGORY_CHOICES
COMPOSITION_SUBCATEGORY_CHOICES_ALL = DEVICE_SUBCATEGORY_CHOICES + COMPONENT_SUBCATEGORY_CHOICES
COMPOSITION_SUBCAT_MAP = {
    **DEVICE_SUBCATEGORIES_BY_CATEGORY,
    **COMPONENT_SUBCATEGORIES_BY_CATEGORY,
}

INSTALLED = AssemblyHistory.STATUS_INSTALLED
VALID_STATUSES = {INSTALLED, AssemblyHistory.STATUS_REMOVED}
STATUS_LABELS = dict(AssemblyHistory.STATUS_CHOICES)

# Подписи статусов — из модели, чтобы не расходились с choices
COMPONENT_LINK_STATUS_OPTIONS = [
    {"value": code, "label": str(label)}
    for code, label in AssemblyHistory.STATUS_CHOICES
]
STATUS_EXTRA_COL = [{
    "key": "status", "title": "Статус", "width": "16%",
    "type": "select", "options": COMPONENT_LINK_STATUS_OPTIONS, "default": INSTALLED,
}]


# ---------------------------------------------------------------------------
# Схемы связей
# ---------------------------------------------------------------------------
def _merged(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Объединение одинаковых категорий (rowspan) в режиме просмотра."""
    schema["ui"]["mergeByKey"] = "category"
    schema["ui"]["mergeColumns"] = ["category"]
    return schema


def build_relation_schemas(sources: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Схемы для карточек: «Состав прибора» и «Входимость»."""
    return {
        "device_relations": _merged(composition_relation_schema(
            title="Состав прибора",
            empty_text="В прибор пока не установлены компоненты или приборы.",
            cat_options=sources.get("INSTANCE_COMPONENT_CATEGORY_CHOICES", []),
            subcat_options=sources.get("INSTANCE_COMPONENT_SUBCATEGORY_CHOICES", []),
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
        )),
        "component_relations": _merged(composition_relation_schema(
            title="Входимость",
            empty_text="Компонент пока не установлен ни в один прибор.",
            cat_options=sources.get("INSTANCE_DEVICE_CATEGORY_CHOICES", []),
            subcat_options=sources.get("INSTANCE_DEVICE_SUBCATEGORY_CHOICES", []),
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
        )),
    }


# ---------------------------------------------------------------------------
# Чтение состава / входимости (SELECT)
# ---------------------------------------------------------------------------
def serialize_instance_row(item: Any, status: str = "", kind: str = "") -> Dict[str, Any]:
    """Строка таблицы связей. kind — 'component' | 'device' (id у них пересекаются)."""
    tpl = item.template
    row = {
        "kind": kind,
        "id": item.id,
        "category": tpl.category or "",
        "category_display": tpl.get_category_display(),
        "subcategory": tpl.subcategory or "",
        "subcategory_display": tpl.get_subcategory_display(),
        "label": f"{tpl.display_name} зав. №{item.serial_number}",
    }
    if status:
        row["status"] = status
    return row


def _sort_rows(rows: List[Dict[str, Any]]) -> None:
    """Категория → подкатегория → наименование: rowspan клеит только соседей."""
    rows.sort(key=lambda r: (
        (r.get("category_display") or "").lower(),
        (r.get("subcategory_display") or "").lower(),
        (r.get("label") or "").lower(),
    ))


def device_relations_payload(obj: DeviceInstance) -> Dict[str, Any]:
    """Прямой состав прибора + кандидаты + схема, суженная до состава шаблона."""
    links = (
        obj.component_links
        .select_related("component__template", "subdevice__template")
        .order_by("id")
    )
    relations: List[Dict[str, Any]] = []
    for link in links:
        if link.component_id:
            relations.append(serialize_instance_row(link.component, link.status, "component"))
        elif link.subdevice_id:
            relations.append(serialize_instance_row(link.subdevice, link.status, "device"))
    _sort_rows(relations)

    comp_tpl_ids = list(obj.template.components.values_list("id", flat=True))
    sub_tpl_ids = list(obj.template.subdevices.values_list("id", flat=True))

    available_relations = [
        serialize_instance_row(c, kind="component")
        for c in ComponentInstance.objects.select_related("template")
        .filter(template_id__in=comp_tpl_ids)
        .order_by("template__category", "template__short_name", "serial_number")
    ]
    available_relations += [
        serialize_instance_row(d, kind="device")
        for d in DeviceInstance.objects.select_related("template")
        .filter(template_id__in=sub_tpl_ids).exclude(id=obj.id)
        .order_by("template__category", "template__short_name", "serial_number")
    ]

    # Категории/подкатегории — только те, что есть в составе шаблона
    allowed_tpls = list(obj.template.components.all()) + list(obj.template.subdevices.all())
    allowed_cats = {t.category for t in allowed_tpls}
    allowed_subs = {t.subcategory for t in allowed_tpls}
    schema = _merged(composition_relation_schema(
        title="Состав прибора",
        empty_text="В прибор пока не установлены компоненты или приборы.",
        cat_options=[
            {"value": v, "label": str(l)}
            for v, l in COMPOSITION_CATEGORY_CHOICES_ALL if v in allowed_cats
        ],
        subcat_options=[
            it for it in attach_parent_category(
                COMPOSITION_SUBCATEGORY_CHOICES_ALL, COMPOSITION_SUBCAT_MAP)
            if it["value"] in allowed_subs
        ],
        extra_columns=STATUS_EXTRA_COL,
        allowDuplicates=True,
    ))

    return {
        "relations": relations,
        "available_relations": available_relations,
        "schema": schema,
    }


def component_relations_payload(obj: ComponentInstance) -> Dict[str, Any]:
    """Входимость компонента: в какие приборы установлен + кандидаты."""
    links = obj.device_links.select_related("device__template").order_by("id")
    relations = [serialize_instance_row(link.device, link.status, "device") for link in links]
    _sort_rows(relations)

    parent_tpl_ids = DeviceTemplateComponent.objects.filter(
        component=obj.template).values_list("device_id", flat=True)
    available_relations = [
        serialize_instance_row(d, kind="device")
        for d in DeviceInstance.objects.select_related("template")
        .filter(template_id__in=parent_tpl_ids)
        .order_by("template__category", "template__short_name", "serial_number")
    ]
    return {
        "relations": relations,
        "available_relations": available_relations,
    }


# ---------------------------------------------------------------------------
# Сохранение связей (дубли / qty / занятые слоты)
# ---------------------------------------------------------------------------
def _parse_rows(raw_rows, kinds, force_kind=None):
    """[(kind, id, status)] с проверкой дублей (kind, id, status)."""
    parsed, seen = [], set()
    for r in raw_rows or []:
        if not isinstance(r, dict):
            continue
        kind = force_kind or r.get("kind")
        rid = clean_str(r.get("id"))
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
    """Первая связь «установлен в ДРУГОЙ прибор». relation: 'component'|'subdevice'."""
    return (
        AssemblyHistory.objects
        .filter(**{f"{relation}_id__in": ids}, status=INSTALLED)
        .exclude(device_id=obj.id)
        .select_related("device__template", f"{relation}__template")
        .first()
    )


def save_device_composition(obj: DeviceInstance, raw_rows) -> None:
    """Полностью перезаписывает состав прибора (компоненты + входящие приборы)."""
    links = _parse_rows(raw_rows, kinds={"component", "device"})

    comp_qty = {l.component_id: l.qty for l in obj.template.template_component_links.all()}
    sub_qty = {l.subdevice_id: l.qty for l in obj.template.subdevice_links.all()}

    comp_map = {
        c.id: c for c in ComponentInstance.objects.select_related("template")
        .filter(id__in=[i for k, i, _ in links if k == "component"])
    }
    dev_map = {
        d.id: d for d in DeviceInstance.objects.select_related("template")
        .filter(id__in=[i for k, i, _ in links if k == "device"])
    }

    installed_counts: Dict[tuple, int] = {}
    for kind, item_id, st in links:
        item = comp_map.get(item_id) if kind == "component" else dev_map.get(item_id)
        if item is None:
            raise ValidationError(MSG.item_not_in_db(kind, item_id))

        limit = (comp_qty if kind == "component" else sub_qty).get(item.template_id)
        if limit is None:
            raise ValidationError(MSG.not_in_composition(
                item.template.display_name, item.serial_number))

        if kind == "device" and item_id == obj.id:
            raise ValidationError(MSG.SELF_INSTALL)

        if st == INSTALLED:
            key = (kind, item.template_id)
            installed_counts[key] = installed_counts.get(key, 0) + 1

    # Норма количества: установленных изделий одного типа не больше qty шаблона
    for (kind, tpl_id), count in installed_counts.items():
        limit = (comp_qty if kind == "component" else sub_qty).get(tpl_id)
        if limit is not None and count > limit:
            tpl_cls = ComponentTemplate if kind == "component" else DeviceTemplate
            tpl = tpl_cls.objects.filter(id=tpl_id).first()
            raise ValidationError(MSG.qty_exceeded(
                limit, tpl.display_name if tpl else f"#{tpl_id}", count))

    # Экземпляр «Установлен» не может числиться в другом приборе
    for kind, relation in (("component", "component"), ("device", "subdevice")):
        ids = [i for k, i, st in links if k == kind and st == INSTALLED]
        if not ids:
            continue
        conflict = _installed_elsewhere(ids, relation, obj)
        if conflict:
            item = getattr(conflict, relation)          # component ИЛИ subdevice
            raise ConflictError(MSG.already_installed(
                kind,
                item.serial_number,
                conflict.device.template.display_name,
                conflict.device.serial_number,
            ))

    obj.component_links.all().delete()
    AssemblyHistory.objects.bulk_create([
        AssemblyHistory(
            device=obj,
            component_id=i if k == "component" else None,
            subdevice_id=i if k == "device" else None,
            status=st,
        )
        for k, i, st in links
    ])


def save_component_membership(obj: ComponentInstance, raw_rows) -> None:
    """Перезаписывает входимость компонента, проверяя слоты целевых приборов."""
    links = _parse_rows(raw_rows, kinds={"device"}, force_kind="device")

    allowed_qty = {
        l.device_id: l.qty
        for l in DeviceTemplateComponent.objects.filter(component=obj.template)
    }
    dev_map = {
        d.id: d for d in DeviceInstance.objects.select_related("template")
        .filter(id__in=[i for _, i, _ in links])
    }
    tpl_name = obj.template.display_name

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

        # Свободен ли слот в ЦЕЛЕВОМ приборе: считаем уже установленные
        # экземпляры того же типа, кроме самого obj (его связь перезаписываем)
        limit = allowed_qty[dev.template_id]
        busy = (
            AssemblyHistory.objects
            .filter(device_id=dev_id,
                    component__template_id=obj.template_id,
                    status=INSTALLED)
            .exclude(component_id=obj.id)
            .count()
        )
        if busy + 1 > limit:
            raise ConflictError(MSG.slot_busy(dev, tpl_name, busy, limit))

    if len(installed_dev_ids) > 1:
        raise ValidationError(MSG.MULTI_INSTALL)

    obj.device_links.all().delete()
    AssemblyHistory.objects.bulk_create([
        AssemblyHistory(device_id=dev_id, component=obj, status=st)
        for _, dev_id, st in links
    ])
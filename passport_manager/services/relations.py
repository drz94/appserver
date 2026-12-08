"""Связи шаблонов: состав прибора и входимость компонента."""
from typing import Any, Dict, List

from core_editor.exceptions import ValidationError
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
)
from passport_manager.services import errors_messages as MSG


def parse_relation_rows(raw_relations: Any) -> List[Dict[str, Any]]:
    """[(kind, id, qty)] с запретом дублей (kind, id). Строки без id пропускаются."""
    rows: List[Dict[str, Any]] = []
    seen = set()
    if not isinstance(raw_relations, list):
        return rows
    for item in raw_relations:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        rid = item.get("id")
        if kind not in ("component", "device") or rid in (None, ""):
            continue
        try:
            rid = int(rid)
        except (TypeError, ValueError):
            continue
        try:
            qty = int(item.get("qty") or 1)
        except (TypeError, ValueError):
            qty = 1
        if (kind, rid) in seen:
            raise ValidationError(MSG.duplicate_pair(
                item.get("label") or f"{kind} #{rid}"))
        seen.add((kind, rid))
        rows.append({"kind": kind, "id": rid, "qty": max(qty, 1)})
    return rows


def _assert_no_subdevice_cycle(parent: DeviceTemplate, subdevice_ids: List[int]) -> None:
    """Запрещает циклы в графе «прибор состоит из приборов» (БИНС←БЧЭ←ОИУС)."""
    if not subdevice_ids:
        return
    if parent.id in subdevice_ids:
        raise ValidationError(MSG.SELF_COMPOSITION)

    graph: Dict[int, List[int]] = {}
    links = (
        DeviceTemplateSubdevice.objects
        .exclude(parent_id=parent.id)
        .values_list("parent_id", "subdevice_id")
    )
    for p_id, s_id in links:
        graph.setdefault(p_id, []).append(s_id)
    graph[parent.id] = list(subdevice_ids)

    stack, visited = list(subdevice_ids), set()
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        for nxt in graph.get(node, []):
            if nxt == parent.id:
                names = dict(
                    DeviceTemplate.objects
                    .filter(id__in=[parent.id, node])
                    .values_list("id", "short_name")
                )
                raise ValidationError(MSG.cycle(
                    names.get(node) or f"#{node}",
                    parent.short_name or parent.designation,
                ))
            stack.append(nxt)


def save_device_composition(obj: DeviceTemplate, rows: List[Dict[str, Any]]) -> None:
    """Полностью заменяет состав прибора-шаблона (компоненты + приборы)."""
    component_rows = [r for r in rows if r["kind"] == "component"]
    subdevice_rows = [r for r in rows if r["kind"] == "device"]
    component_ids = {r["id"] for r in component_rows}
    subdevice_ids = {r["id"] for r in subdevice_rows}

    found = set(ComponentTemplate.objects.filter(id__in=component_ids)
                .values_list("id", flat=True))
    if found != component_ids:
        raise ValidationError(MSG.COMPONENT_NOT_IN_DB)
    found = set(DeviceTemplate.objects.filter(id__in=subdevice_ids)
                .values_list("id", flat=True))
    if found != subdevice_ids:
        raise ValidationError(MSG.DEVICE_NOT_IN_DB)

    _assert_no_subdevice_cycle(obj, list(subdevice_ids))

    DeviceTemplateComponent.objects.filter(device=obj).delete()
    DeviceTemplateComponent.objects.bulk_create([
        DeviceTemplateComponent(device=obj, component_id=r["id"], qty=r["qty"])
        for r in component_rows
    ])
    DeviceTemplateSubdevice.objects.filter(parent=obj).delete()
    DeviceTemplateSubdevice.objects.bulk_create([
        DeviceTemplateSubdevice(parent=obj, subdevice_id=r["id"], qty=r["qty"])
        for r in subdevice_rows
    ])


def save_component_membership(obj: ComponentTemplate, rows: List[Dict[str, Any]]) -> None:
    """Обновляет входимость компонента. qty существующих связей не трогаем."""
    device_ids = {r["id"] for r in rows if r["kind"] == "device"}
    found = set(DeviceTemplate.objects.filter(id__in=device_ids)
                .values_list("id", flat=True))
    if found != device_ids:
        raise ValidationError(MSG.MEMBERSHIP_NOT_IN_DB)

    existing = DeviceTemplateComponent.objects.filter(component=obj)
    existing_ids = set(existing.values_list("device_id", flat=True))
    # Удаляем только снятые связи — qty остальных не трогаем
    existing.exclude(device_id__in=device_ids).delete()
    DeviceTemplateComponent.objects.bulk_create([
        DeviceTemplateComponent(device_id=d_id, component=obj, qty=1)
        for d_id in device_ids - existing_ids
    ])
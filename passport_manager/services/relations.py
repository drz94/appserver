"""Связи шаблонов: схемы, чтение состава/входимости и сохранение с проверками.

Правила уровня шаблонов (в отличие от production, где считаются экземпляры):
  • один и тот же объект (kind + id) не может входить в состав дважды;
  • состав прибора смешанный: компоненты И приборы (БЧЭ ← ОИУС);
  • граф «прибор состоит из приборов» обязан быть ацикличным;
  • количество (qty) — шаблонная норма, редактируется только со стороны прибора;
    на карточке компонента входимость меняется без touching qty.

Имена шаблонов берутся из модели: tpl.display_name
(passport_manager.models.TemplateNaming).
"""
from typing import Any, Dict, List, Tuple

from core_editor.exceptions import ValidationError
from core_editor.relations import composition_relation_schema, serialize_composition_item
from core_editor.utils import as_int
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
)
from passport_manager.services import errors_messages as MSG

# Колонка количества — только в составе прибора (шаблонная норма).
QTY_COLUMN = {
    "key": "qty", "title": "Кол-во", "type": "integer",
    "default": 1, "min": 1, "width": "8%",
}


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
        # Состав прибора смешанный: компоненты И приборы
        "device_relations": _merged(composition_relation_schema(
            title="Состав прибора",
            empty_text="Отсутствует",
            cat_options=sources.get("COMPOSITION_CATEGORY_CHOICES", []),
            subcat_options=sources.get("COMPOSITION_SUBCATEGORY_CHOICES", []),
            extra_columns=[QTY_COLUMN],
        )),
        # Компонент может входить только в приборы; qty здесь не редактируется
        "component_relations": _merged(composition_relation_schema(
            title="Входимость",
            empty_text="Отсутствует",
            cat_options=sources.get("DEVICE_CATEGORY_CHOICES", []),
            subcat_options=sources.get("DEVICE_SUBCATEGORY_CHOICES", []),
        )),
    }


# ---------------------------------------------------------------------------
# Чтение состава / входимости (SELECT)
# ---------------------------------------------------------------------------
def _sort_rows(rows: List[Dict[str, Any]]) -> None:
    """Категория → подкатегория → наименование.

    Объединение ячеек на фронте клеит только соседние строки, поэтому
    сортировка обязательна на чтении. Один код всегда даёт один display,
    так что одинаковые категории гарантированно оказываются рядом.
    """
    rows.sort(key=lambda r: (
        (r.get("category_display") or r.get("category") or "").lower(),
        (r.get("subcategory_display") or r.get("subcategory") or "").lower(),
        (r.get("label") or "").lower(),
    ))


def serialize_device_composition(obj: DeviceTemplate) -> List[Dict[str, Any]]:
    """Прямой состав прибора-шаблона: компоненты + приборы, с количеством."""
    rows = [
        serialize_composition_item("component", link.component, link.qty)
        for link in obj.template_component_links.select_related("component")
    ]
    rows += [
        serialize_composition_item("device", link.subdevice, link.qty)
        for link in obj.subdevice_links.select_related("subdevice")
    ]
    _sort_rows(rows)
    return rows


def available_composition_options(exclude_device_id: Any = None) -> List[Dict[str, Any]]:
    """Всё, что можно положить в состав прибора: компоненты и приборы (кроме себя)."""
    options = [
        serialize_composition_item("component", c)
        for c in ComponentTemplate.objects.all()
        .order_by("category", "subcategory", "short_name")
    ]
    devices_qs = DeviceTemplate.objects.all().order_by("category", "subcategory", "short_name")
    if exclude_device_id:
        devices_qs = devices_qs.exclude(id=exclude_device_id)
    options += [serialize_composition_item("device", d) for d in devices_qs]
    return options


def component_membership_payload(
    obj: ComponentTemplate,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(relations, available) для карточки компонента: в какие приборы входит."""
    relations = [
        serialize_composition_item("device", link.device, link.qty)
        for link in obj.template_device_links.select_related("device")
    ]
    _sort_rows(relations)
    available = [
        serialize_composition_item("device", d)
        for d in DeviceTemplate.objects.all()
        .order_by("category", "subcategory", "short_name")
    ]
    return relations, available


# ---------------------------------------------------------------------------
# Разбор строк таблицы связей
# ---------------------------------------------------------------------------
def parse_relation_rows(raw_relations: Any) -> List[Dict[str, Any]]:
    """[{kind, id, qty}] с запретом дублей (kind, id). Строки без id пропускаются.

    Вызывается в passport_service ДО транзакции: дубль — это ошибка ввода,
    а не конфликт данных, и пользователю надо показать её сразу.
    """
    rows: List[Dict[str, Any]] = []
    seen = set()
    if not isinstance(raw_relations, list):
        return rows
    for item in raw_relations:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        rid = as_int(item.get("id"))
        if kind not in ("component", "device") or rid is None:
            continue
        if (kind, rid) in seen:
            raise ValidationError(MSG.duplicate_pair(
                item.get("label") or f"{kind} #{rid}"))
        seen.add((kind, rid))
        rows.append({"kind": kind, "id": rid, "qty": max(as_int(item.get("qty"), 1), 1)})
    return rows


# ---------------------------------------------------------------------------
# Сохранение связей
# ---------------------------------------------------------------------------
def _assert_no_subdevice_cycle(parent: DeviceTemplate, subdevice_ids: List[int]) -> None:
    """Запрещает циклы в графе «прибор состоит из приборов» (БИНС←БЧЭ←ОИУС).

    Граф строится по шаблонам; текущие рёбра parent заменяются новыми.
    Если из какого-то входящего прибора достижим сам parent — это цикл.
    """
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
                # display_name — property модели, в values_list его не взять
                names = {
                    t.id: t.display_name
                    for t in DeviceTemplate.objects.filter(id__in=[parent.id, node])
                }
                raise ValidationError(MSG.cycle(
                    names.get(node) or f"#{node}",
                    names.get(parent.id) or parent.display_name,
                ))
            stack.append(nxt)


def save_device_composition(obj: DeviceTemplate, rows: List[Dict[str, Any]]) -> None:
    """Полностью заменяет состав прибора-шаблона (компоненты + приборы).

    Принимает УЖЕ разобранные строки (parse_relation_rows) — в отличие от
    production, где save_* парсят сырой payload сами.
    """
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
    """Обновляет входимость компонента в приборы.

    qty существующих связей сохраняется: на карточке компонента эта колонка
    не редактируется. Новым связям ставится qty=1.
    """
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
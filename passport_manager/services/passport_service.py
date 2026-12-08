"""Бизнес-логика создания, сохранения и удаления паспортов."""

from typing import Any, Dict, List
import re
from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import (
    apply_fields,
    assert_no_future_dates,
    validate_required,
)
from core_editor.tables import extract_tables, save_tables
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
    PassportTemplate,
)
from passport_manager.services.selectors import (
    SCHEMA_BUILDERS,
    enrich_fields,
)
from passport_manager.services.sources import get_sources, invalidate_sources_cache
from passport_manager.services.tree import get_trees_data
from passport_manager.table_schema import passport_tables_schema



def clone_passport_data(source_obj: Any, target_obj: Any, target_tpl: PassportTemplate) -> None:
    if source_obj.passport_template:
        tables_spec = passport_tables_schema()
        copied_tables = extract_tables(source_obj.passport_template, tables_spec)
        save_tables(target_tpl, copied_tables, tables_spec)

    if isinstance(source_obj, DeviceTemplate):
        DeviceTemplateComponent.objects.bulk_create([
            DeviceTemplateComponent(
                device=target_obj, component_id=link.component_id, qty=link.qty,
            )
            for link in source_obj.template_component_links.all()
        ])
        DeviceTemplateSubdevice.objects.bulk_create([
            DeviceTemplateSubdevice(
                parent=target_obj, subdevice_id=link.subdevice_id, qty=link.qty,
            )
            for link in source_obj.subdevice_links.all()
        ])
    elif isinstance(source_obj, ComponentTemplate):
        DeviceTemplateComponent.objects.bulk_create([
            DeviceTemplateComponent(
                device_id=link.device_id, component=target_obj, qty=link.qty,
            )
            for link in source_obj.template_device_links.all()
        ])

def _parse_relation_rows(raw_relations: Any) -> List[Dict[str, Any]]:
    """Разбирает строки таблицы связей в [(kind, id, qty)]. Строки без id пропускаются."""
    rows: List[Dict[str, Any]] = []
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
        rows.append({"kind": kind, "id": rid, "qty": max(qty, 1)})
    return rows


def _assert_unique_pairs(rows: List[Dict[str, Any]]) -> None:
    """Один и тот же объект (kind+id) не может встречаться в составе дважды."""
    seen = set()
    for row in rows:
        pair = (row["kind"], row["id"])
        if pair in seen:
            label = row.get("label") or f"{row['kind']} #{row['id']}"
            raise ValidationError(f"«{label}» добавлен в состав дважды")
        seen.add(pair)


def _assert_no_subdevice_cycle(parent: DeviceTemplate, subdevice_ids: List[int]) -> None:
    """Запрещает циклы в графе «прибор состоит из приборов» (БИНС←БЧЭ←ОИУС).

    Граф строится по шаблонам; текущие рёбра parent заменяются новыми.
    Если из какого-то входящего прибора достижим сам parent — это цикл.
    """
    if not subdevice_ids:
        return

    if parent.id in subdevice_ids:
        raise ValidationError("Прибор не может входить в состав самого себя")

    graph: Dict[int, List[int]] = {}
    links = (
        DeviceTemplateSubdevice.objects
        .exclude(parent_id=parent.id)
        .values_list("parent_id", "subdevice_id")
    )
    for p_id, s_id in links:
        graph.setdefault(p_id, []).append(s_id)
    graph[parent.id] = list(subdevice_ids)

    stack = list(subdevice_ids)
    visited = set()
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
                sub_name = names.get(node) or f"#{node}"
                parent_name = parent.short_name or parent.designation
                raise ValidationError(
                    f"Нельзя добавить «{sub_name}»: получится циклический состав "
                    f"(«{parent_name}» уже входит в его состав)"
                )
            stack.append(nxt)


def _save_device_composition(obj: DeviceTemplate, rows: List[Dict[str, Any]]) -> None:
    """Полностью заменяет состав прибора-шаблона (компоненты + приборы)."""
    component_rows = [r for r in rows if r["kind"] == "component"]
    subdevice_rows = [r for r in rows if r["kind"] == "device"]

    component_ids = {r["id"] for r in component_rows}
    subdevice_ids = {r["id"] for r in subdevice_rows}

    found_components = set(
        ComponentTemplate.objects.filter(id__in=component_ids).values_list("id", flat=True)
    )
    if found_components != component_ids:
        raise ValidationError("В составе есть компонент, которого нет в базе")

    found_subdevices = set(
        DeviceTemplate.objects.filter(id__in=subdevice_ids).values_list("id", flat=True)
    )
    if found_subdevices != subdevice_ids:
        raise ValidationError("В составе есть прибор, которого нет в базе")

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


def _save_component_membership(obj: ComponentTemplate, rows: List[Dict[str, Any]]) -> None:
    """Обновляет входимость компонента в приборы.

    Количество (qty) существующих связей сохраняется: на карточке компонента
    эта колонка не редактируется. Новым связям ставится qty=1.
    """
    device_ids = {r["id"] for r in rows if r["kind"] == "device"}

    found = set(
        DeviceTemplate.objects.filter(id__in=device_ids).values_list("id", flat=True)
    )
    if found != device_ids:
        raise ValidationError("Во входимости есть прибор, которого нет в базе")

    existing = DeviceTemplateComponent.objects.filter(component=obj)
    existing_ids = set(existing.values_list("device_id", flat=True))

    # Удаляем только снятые связи — qty остальных не трогаем
    existing.exclude(device_id__in=device_ids).delete()

    new_ids = device_ids - existing_ids
    DeviceTemplateComponent.objects.bulk_create([
        DeviceTemplateComponent(device_id=d_id, component=obj, qty=1)
        for d_id in new_ids
    ])


def _get_model(obj_type: str) -> Any:
    if obj_type == "device":
        return DeviceTemplate
    if obj_type == "component":
        return ComponentTemplate
    raise ValidationError("Неверный тип объекта")


def _get_or_create_passport(obj: Any) -> PassportTemplate:
    if obj.passport_template:
        return obj.passport_template
    tpl = PassportTemplate.objects.create(version=1)
    obj.passport_template = tpl
    obj.save(update_fields=["passport_template"])
    return tpl

def _natural_order_key(order_val: Any):
    """Сортирует '1', '2', '10', '010', '10а' в естественном числовом порядке."""
    s = str(order_val or "").strip()
    m = re.match(r"^(\d+)(.*)$", s)
    if m:
        return (0, int(m.group(1)), m.group(2).lower())
    return (1, 0, s.lower())


def _fill_passport_orders(tables_payload: Dict[str, Any]) -> None:
    """Проставляет order с шагом 1 только в строках, где он не задан вручную."""
    rows = tables_payload.get("passport")
    if not isinstance(rows, list):
        return

    # Находим максимальный числовой номер среди уже заполненных вручную строк
    max_num = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        raw = str(r.get("order") or "").strip()
        m = re.match(r"^(\d+)", raw)
        if m:
            max_num = max(max_num, int(m.group(1)))

    # Заполняем пустые order по порядку с шагом 1
    for r in rows:
        if not isinstance(r, dict):
            continue
        has_data = str(r.get("operation") or "").strip() or str(r.get("content") or "").strip()
        if not has_data:
            continue
        if not str(r.get("order") or "").strip():
            max_num += 1
            r["order"] = str(max_num)
def _split_fields_by_target(fields: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Разделяет схему на поля основной модели (self) и поля паспорта (PassportTemplate)."""
    main_fields: List[Dict[str, Any]] = []
    tpl_fields: List[Dict[str, Any]] = []

    for f in fields:
        item = dict(f)
        if item.get("target") == "PassportTemplate":
            item["target"] = "self"
            tpl_fields.append(item)
        else:
            item["target"] = "self"
            main_fields.append(item)

    return {"main": main_fields, "tpl": tpl_fields}


def create_object(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    values = body.get("values")
    if not isinstance(values, dict):
        values = {}

    model_cls = _get_model(obj_type)
    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    split = _split_fields_by_target(fields)

    validate_required(split["main"], values)

    copy_from_id = values.get("copy_from_id")

    try:
        with transaction.atomic():
            obj = model_cls()
            apply_fields(obj, values, split["main"])
            obj.save()

            tpl = PassportTemplate.objects.create(version=1)
            obj.passport_template = tpl
            obj.save(update_fields=["passport_template"])

            if copy_from_id and str(copy_from_id).isdigit():
                source_obj = model_cls.objects.filter(id=int(copy_from_id)).first()
                if source_obj:
                    clone_passport_data(source_obj, obj, tpl)

        invalidate_sources_cache()
    except IntegrityError as exc:
        raise ConflictError("Такой децимальный номер уже существует") from exc

    return {
        "object_id": obj.id,
        "object_type": obj_type,
        "trees": get_trees_data(),
    }


def save_template(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id = body.get("object_id")
    values = body.get("values")
    tables_payload = body.get("tables")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Некорректные параметры запроса")

    if not isinstance(values, dict):
        values = {}
    if not isinstance(tables_payload, dict):
        tables_payload = {}

    relation_rows = _parse_relation_rows(body.get("relations"))
    _assert_unique_pairs(relation_rows)

    model_cls = _get_model(obj_type)
    sources = get_sources()
    raw_fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    ordered_fields = sorted(raw_fields, key=lambda f: bool(f.get("depends_on")))
    split = _split_fields_by_target(ordered_fields)

    validate_required(ordered_fields, values)
    assert_no_future_dates(values, ordered_fields)

    try:
        with transaction.atomic():
            try:
                obj = model_cls.objects.get(id=obj_id)
            except model_cls.DoesNotExist:
                raise NotFoundError(f"Объект с ID {obj_id} не найден")

            tpl = _get_or_create_passport(obj)

            apply_fields(obj, values, split["main"])
            apply_fields(tpl, values, split["tpl"])
            obj.save()
            tpl.save()

            _fill_passport_orders(tables_payload)

            updated_tables = save_tables(
                parent=tpl,
                tables_payload=tables_payload,
                tables_spec=passport_tables_schema(),
            )
            if isinstance(updated_tables.get("passport"), list):
                updated_tables["passport"].sort(
                    key=lambda r: (_natural_order_key(r.get("order")), r.get("id") or 0)
                )

            if obj_type == "device":
                _save_device_composition(obj, relation_rows)
            else:
                _save_component_membership(obj, relation_rows)

    except IntegrityError as exc:
        raise ConflictError("Такой децимальный номер уже существует") from exc

    return {
        "template_id": tpl.id,
        "panel_title": obj.short_name or obj.designation,
        "trees": get_trees_data(),
        "tables": updated_tables,
    }


def delete_template(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id = body.get("object_id")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Не указан объект")

    model_cls = _get_model(obj_type)

    with transaction.atomic():
        try:
            obj = model_cls.objects.get(id=obj_id)
        except model_cls.DoesNotExist:
            raise NotFoundError(f"Объект с ID {obj_id} не найден")

        if obj.passport_template:
            obj.passport_template.delete()
        obj.delete()

    return {
        "trees": get_trees_data(),
    }

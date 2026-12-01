"""Бизнес-логика создания, сохранения и удаления паспортов."""

from typing import Any, Dict, List

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import apply_fields, validate_required
from core_editor.tables import extract_tables, save_tables
from core_editor.relations import extract_valid_relation_ids
from passport_manager.models import ComponentTemplate, DeviceTemplate, PassportTemplate
from passport_manager.services.selectors import SCHEMA_BUILDERS, enrich_fields
from passport_manager.services.sources import get_sources, invalidate_sources_cache
from passport_manager.services.tree import get_trees_data
from passport_manager.table_schema import passport_tables_schema



def clone_passport_data(source_obj: Any, target_obj: Any, target_tpl: PassportTemplate) -> None:
    if source_obj.passport_template:
        tables_spec = passport_tables_schema()
        copied_tables = extract_tables(source_obj.passport_template, tables_spec)
        save_tables(target_tpl, copied_tables, tables_spec)

    if isinstance(source_obj, DeviceTemplate):
        target_obj.components.set(source_obj.components.all())
    elif isinstance(source_obj, ComponentTemplate):
        target_obj.device_templates.set(source_obj.device_templates.all())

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
    raw_relations = body.get("relation_ids")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Некорректные параметры запроса")

    if not isinstance(values, dict):
        values = {}
    if not isinstance(tables_payload, dict):
        tables_payload = {}
    if not isinstance(raw_relations, list):
        raw_relations = []

    relation_ids = extract_valid_relation_ids(
        body.get("relations"),
        fallback_ids=body.get("relation_ids"),
    )

    model_cls = _get_model(obj_type)
    sources = get_sources()
    raw_fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    ordered_fields = sorted(raw_fields, key=lambda f: bool(f.get("depends_on")))
    split = _split_fields_by_target(ordered_fields)

    validate_required(ordered_fields, values)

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

            updated_tables = save_tables(
                parent=tpl,
                tables_payload=tables_payload,
                tables_spec=passport_tables_schema(),
            )

            if obj_type == "device":
                obj.components.set(relation_ids)
            else:
                obj.device_templates.set(relation_ids)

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

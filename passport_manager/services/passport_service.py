"""Бизнес-логика создания, сохранения и удаления паспортов (шаблонов изделий)."""
from typing import Any, Dict, List

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import apply_fields, assert_no_future_dates, validate_required
from core_editor.tables import save_tables
from passport_manager.models import ComponentTemplate, DeviceTemplate, PassportTemplate
from passport_manager.services import errors_messages as MSG
from passport_manager.services.passport_creator import (
    clone_passport_data,
    fill_passport_orders,
    get_or_create_passport,
    natural_order_key,
)
from passport_manager.services.fields import (
    parse_relation_rows,
    save_component_membership,
    save_device_composition,
)
from passport_manager.services.fields import SCHEMA_BUILDERS, enrich_fields
from passport_manager.services.selectors import SCHEMA_BUILDERS, enrich_fields
from passport_manager.services.sources import get_sources, invalidate_sources_cache
from passport_manager.services.tree import get_trees_data
from passport_manager.table_schema import passport_tables_schema


def _get_model(obj_type: str) -> Any:
    if obj_type == "device":
        return DeviceTemplate
    if obj_type == "component":
        return ComponentTemplate
    raise ValidationError(MSG.BAD_OBJECT_TYPE)


def _split_fields_by_target(fields: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Поля основной модели (self) и поля паспорта (PassportTemplate)."""
    main_fields, tpl_fields = [], []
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
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), get_sources())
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
        raise ConflictError(MSG.DESIGNATION_EXISTS) from exc

    return {
        "object_id":   obj.id,
        "object_type": obj_type,
        "trees":       get_trees_data(),
    }


def save_template(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id = body.get("object_id")
    values = body.get("values")
    tables_payload = body.get("tables")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.BAD_REQUEST)
    if not isinstance(values, dict):
        values = {}
    if not isinstance(tables_payload, dict):
        tables_payload = {}

    # Дубли (kind, id) отклоняются сразу при разборе
    relation_rows = parse_relation_rows(body.get("relations"))

    model_cls = _get_model(obj_type)
    raw_fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), get_sources())
    ordered_fields = sorted(raw_fields, key=lambda f: bool(f.get("depends_on")))
    split = _split_fields_by_target(ordered_fields)
    validate_required(ordered_fields, values)
    assert_no_future_dates(values, ordered_fields)

    try:
        with transaction.atomic():
            try:
                obj = model_cls.objects.get(id=obj_id)
            except model_cls.DoesNotExist:
                raise NotFoundError(MSG.object_not_found(obj_id))

            tpl = get_or_create_passport(obj)
            apply_fields(obj, values, split["main"])
            apply_fields(tpl, values, split["tpl"])
            obj.save()
            tpl.save()

            fill_passport_orders(tables_payload)
            updated_tables = save_tables(
                parent=tpl,
                tables_payload=tables_payload,
                tables_spec=passport_tables_schema(),
            )
            if isinstance(updated_tables.get("passport"), list):
                updated_tables["passport"].sort(
                    key=lambda r: (natural_order_key(r.get("order")), r.get("id") or 0)
                )

            if obj_type == "device":
                save_device_composition(obj, relation_rows)
            else:
                save_component_membership(obj, relation_rows)
    except IntegrityError as exc:
        raise ConflictError(MSG.DESIGNATION_EXISTS) from exc

    return {
        "template_id": tpl.id,
        "panel_title": obj.short_name or obj.designation,
        "trees":       get_trees_data(),
        "tables":      updated_tables,
    }


def delete_template(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id = body.get("object_id")
    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.NO_OBJECT)

    model_cls = _get_model(obj_type)
    with transaction.atomic():
        try:
            obj = model_cls.objects.get(id=obj_id)
        except model_cls.DoesNotExist:
            raise NotFoundError(MSG.object_not_found(obj_id))
        if obj.passport_template:
            obj.passport_template.delete()
        obj.delete()

    return {"trees": get_trees_data()}
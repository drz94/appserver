"""Бизнес-логика создания, сохранения и удаления экземпляров в производстве."""
from typing import Any, Dict

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import apply_fields, assert_no_future_dates, validate_required
from core_editor.tables import save_tables
from core_editor.utils import as_int
from passport_manager.models import ComponentTemplate, DeviceTemplate
from production.models import ComponentInstance, DeviceInstance
from production.services import errors_messages as MSG
from production.services.factory import (
    get_or_create_passport,
    passport_table_keys,
    passport_values,
    rebuild_passport_from_template,
    sync_passport_header,
)
from production.services.fields import SCHEMA_BUILDERS, enrich_fields
from production.services.helpers import expand_serial_numbers
from production.services.tables import extract_instance_tables
from production.services.relations import (
    save_device_composition,
    save_component_membership,
)
from production.services.sources import get_sources, invalidate_sources_cache
from production.services.tree import get_trees_data
from production.services.ui import panel_title
from production.table_schema import production_tables_schema


# ---------------------------------------------------------------------------
# Формирование заголовков
# ---------------------------------------------------------------------------
def _get_models(obj_type: str):
    if obj_type == "device":
        return DeviceInstance, DeviceTemplate
    if obj_type == "component":
        return ComponentInstance, ComponentTemplate
    raise ValidationError(MSG.BAD_OBJECT_TYPE)


def _instance_values(obj: Any, passport, obj_type: str) -> Dict[str, Any]:
    """Производные поля карточки: статусные даты + состояние паспорта."""
    return {
        "status_changed_at": obj.status_changed_at.strftime("%Y-%m-%d") if obj.status_changed_at else None,
        "updated_at":        obj.updated_at.strftime("%Y-%m-%d") if obj.updated_at else None,
        **passport_values(passport, obj, obj_type),
    }


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
def create_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    values = body.get("values")
    if not isinstance(values, dict):
        values = {}

    inst_cls, tpl_cls = _get_models(obj_type)
    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    editable_fields = [f for f in fields if not f.get("readonly")]

    validate_required(editable_fields, values)
    assert_no_future_dates(values, editable_fields)

    tpl_id = as_int(values.get("template_id"))
    if tpl_id is None or not tpl_cls.objects.filter(id=tpl_id).exists():
        raise ValidationError(MSG.TEMPLATE_NOT_CHOSEN)

    parsed = expand_serial_numbers(values.get("serial_number"))
    if not parsed.ok:
        raise ValidationError(MSG.serial_error(parsed.error))
    serials = parsed.serials

    try:
        with transaction.atomic():
            existing = sorted(
                inst_cls.objects
                .filter(template_id=int(tpl_id), serial_number__in=serials)
                .values_list("serial_number", flat=True)
            )
            if existing:
                raise ConflictError(
                    MSG.serials_exist(existing),
                    payload={"existing_serials": existing},
                )

            model_fields = [f for f in editable_fields if f.get("target") == "self"]
            created_ids = []
            for serial in serials:
                obj = inst_cls()
                apply_fields(obj, {**values, "serial_number": serial}, model_fields)
                obj.save()
                if values.get("created_at"):
                    obj.created_at = values["created_at"]
                    obj.save(update_fields=["created_at"])
                created_ids.append(obj.id)
                # Рабочий паспорт создаётся сигналом post_save (production/signals.py)

        invalidate_sources_cache()
    except IntegrityError as exc:
        raise ConflictError(MSG.SERIAL_EXISTS) from exc

    return {
        "object_id":   created_ids[0],   # первый — для авто-выбора в дереве
        "object_ids":  created_ids,
        "object_type": obj_type,
        "trees":       get_trees_data(),
    }


def save_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    """Сохранение карточки экземпляра: поля, таблицы и связи."""
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")
    values   = body.get("values") or {}
    tables_payload = body.get("tables") or {}

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.BAD_REQUEST)

    inst_cls, _ = _get_models(obj_type)
    sources = get_sources()
    fields = [
        f for f in enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
        if not f.get("readonly") and not f.get("create_only")
    ]
    validate_required(fields, values)
    assert_no_future_dates(values, fields)

    try:
        with transaction.atomic():
            try:
                obj = (
                    inst_cls.objects
                    .select_related("template__passport_template")
                    .get(id=obj_id)
                )
            except inst_cls.DoesNotExist:
                raise NotFoundError(MSG.instance_not_found(obj_id))

            if values.get("created_at") == "":
                values["created_at"] = None
            apply_fields(obj, values, fields)
            obj.save()

            # Паспорт: последний или новый из шаблона + согласование шапки
            passport = get_or_create_passport(obj, obj_type)
            sync_passport_header(passport, obj, obj_type)

            # readonly-таблицы (рабочий паспорт) не сохраняем: строки
            # не пересоздаются, отметки о выполнении остаются нетронутыми
            tables_spec    = production_tables_schema(obj_type)
            passport_specs = [
                s for s in tables_spec
                if s.get("owner") == "passport" and not s.get("ui", {}).get("readonly")
            ]
            instance_specs = [s for s in tables_spec if s.get("owner") == "instance"]

            save_tables(passport, tables_payload, passport_specs)
            if instance_specs:
                save_tables(obj, tables_payload, instance_specs)

            # Связи: состав прибора ИЛИ входимость компонента
            if obj_type == "device":
                save_device_composition(obj, body.get("relations"))
            else:
                save_component_membership(obj, body.get("relations"))

            updated_tables = extract_instance_tables(obj, passport, tables_spec)
    except IntegrityError as exc:
        raise ConflictError(MSG.INTEGRITY_CONFLICT) from exc

    return {
        "panel_title": panel_title(obj, obj_type),
        "trees":       get_trees_data(),
        "tables":      updated_tables,
        "values":      _instance_values(obj, passport, obj_type),
    }


def update_passport(body: Dict[str, Any]) -> Dict[str, Any]:
    """Пересборка рабочего паспорта по актуальной версии шаблона.

    Отметки о выполнении сохраняются у совпавших операций (№ п/п + название).
    Остальные таблицы и связи не трогаем: несохранённые правки в карточке
    остаются на клиенте, поэтому в ответе только паспортные таблицы.
    """
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.BAD_REQUEST)

    inst_cls, _ = _get_models(obj_type)

    try:
        with transaction.atomic():
            try:
                obj = (
                    inst_cls.objects
                    .select_related("template__passport_template")
                    .get(id=obj_id)
                )
            except inst_cls.DoesNotExist:
                raise NotFoundError(MSG.instance_not_found(obj_id))

            passport = get_or_create_passport(obj, obj_type)
            passport = rebuild_passport_from_template(passport, obj, obj_type)

            tables_spec = production_tables_schema(obj_type)
            keys = passport_table_keys(tables_spec)
            tables = extract_instance_tables(obj, passport, tables_spec)
            passport_tables = {k: tables[k] for k in keys if k in tables}
    except IntegrityError as exc:
        raise ConflictError(MSG.INTEGRITY_CONFLICT) from exc

    return {
        "panel_title": panel_title(obj, obj_type),
        "tables":      passport_tables,
        "values":      _instance_values(obj, passport, obj_type),
    }


def delete_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.NO_OBJECT)

    inst_cls, _ = _get_models(obj_type)
    with transaction.atomic():
        try:
            obj = inst_cls.objects.get(id=obj_id)
        except inst_cls.DoesNotExist:
            raise NotFoundError(MSG.instance_not_found(obj_id))
        obj.passports.all().delete()
        obj.delete()

    return {
        "trees": get_trees_data(),
    }
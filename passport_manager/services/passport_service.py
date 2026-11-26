"""Бизнес-логика создания, сохранения и удаления паспортов."""

from typing import Any, Dict, List

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import apply_fields, validate_required
from core_editor.rows import replace_rows
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    PassportTemplate,
    PassportTemplateExtraField,
    PassportTemplateRow,
    PassportAttachment
)
from passport_manager.services.selectors import (
    SCHEMA_BUILDERS,
    build_table_schemas,
    enrich_fields,
    get_passport_row_keys,
)
from passport_manager.services.sources import get_sources
from passport_manager.services.tree import get_trees_data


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

    try:
        with transaction.atomic():
            obj = model_cls()
            apply_fields(obj, values, split["main"])
            obj.save()

            tpl = PassportTemplate.objects.create(version=1)
            obj.passport_template = tpl
            obj.save(update_fields=["passport_template"])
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
    rows = body.get("rows")
    raw_relations = body.get("relation_ids")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Некорректные параметры запроса")

    if not isinstance(values, dict):
        values = {}
    if not isinstance(rows, list):
        rows = []
    if not isinstance(raw_relations, list):
        raw_relations = []

    relation_ids: List[int] = []
    for x in raw_relations:
        if str(x).isdigit():
            relation_ids.append(int(x))

    model_cls = _get_model(obj_type)
    sources = get_sources()
    raw_fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    ordered_fields = sorted(raw_fields, key=lambda f: bool(f.get("depends_on")))
    split = _split_fields_by_target(ordered_fields)

    validate_required(ordered_fields, values)

    # Нормализуем строки таблицы паспорта перед передачей в core_editor.rows
    passport_cols = build_table_schemas()["passport"]
    row_keys = get_passport_row_keys()

    prepared_rows: List[Dict[str, Any]] = []
    for idx, r in enumerate(rows, start=1):
        row_dict: Dict[str, Any] = {}
        for col in passport_cols:
            key = col["key"]
            raw = r.get(key)
            if raw is not None and str(raw).strip() != "":
                row_dict[key] = str(raw).strip()
            elif key == "order":
                row_dict[key] = str(idx)
            else:
                row_dict[key] = col.get("default", "")
        prepared_rows.append(row_dict)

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

            replace_rows(
                parent=tpl,
                rows_data=prepared_rows,
                row_model=PassportTemplateRow,
                row_fields=row_keys,
                template_fk="template",
                require_keys=("operation", "content"),
            )

            if obj_type == "device":
                obj.components.set(relation_ids)
            else:
                obj.device_templates.set(relation_ids)
                
            raw_extra = body.get("extra_rows")
            if raw_extra is None:
                raw_extra = [
                    {"name": f.name, "default_value": f.default_value}
                    for f in tpl.extra_fields.all()
                ]
            elif not isinstance(raw_extra, list):
                raw_extra = []

            prepared_extra: List[Dict[str, Any]] = []
            for item in raw_extra:
                prepared_extra.append({
                    "name": str(item.get("name") or "").strip(),
                    "default_value": str(item.get("default_value") or "").strip(),
                })
            replace_rows(
                parent=tpl,
                rows_data=prepared_extra,
                row_model=PassportTemplateExtraField,
                row_fields=["name", "default_value"],
                template_fk="template",
                require_keys=("name",),
            )
            raw_attachments = body.get("attachments")
            if raw_attachments is None:
                raw_attachments = [
                    {"attach_type": a.attach_type, "url": a.url, "note": a.note}
                    for a in tpl.attachments.all()
                ]
            elif not isinstance(raw_attachments, list):
                raw_attachments = []

            prepared_attachments: List[Dict[str, Any]] = []
            for item in raw_attachments:
                url = str(item.get("url") or "").strip()
                if not url:
                    continue   # пустые строки отбрасываем
                prepared_attachments.append({
                    "attach_type": str(item.get("attach_type") or "").strip(),
                    "url":         url,
                    "note":        str(item.get("note") or "").strip(),
                })

            replace_rows(
                parent=tpl,
                rows_data=prepared_attachments,
                row_model=PassportAttachment,
                row_fields=["attach_type", "url", "note"],
                template_fk="template",
                require_keys=(),      # url уже проверили выше
            )
    except IntegrityError as exc:
        raise ConflictError("Такой децимальный номер уже существует") from exc

    return {
        "template_id": tpl.id,
        "panel_title": obj.short_name or obj.designation,
        "trees": get_trees_data(),
        "attachments": [{"id": a.id, "attach_type": a.attach_type, "url": a.url, "note": a.note} for a in tpl.attachments.all()]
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
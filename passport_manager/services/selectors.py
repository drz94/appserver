"""Чтение схем, паспортов и связей (только SELECT-операции)."""

from typing import Any, Dict, List
from django.db.models.fields import NOT_PROVIDED
from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.schema import extract_values
from passport_manager.constants import OPERATION_NAMES_FOR_PASSPORT
from passport_manager.form_schema import component_meta_fields, device_meta_fields
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    PassportTemplate,
    PassportAttachment,
    PassportTemplateExtraField,
    PassportTemplateRow,
)
from passport_manager.services.sources import get_sources

SECTION_TITLES = {
    "passport":            "Паспорт",
    "device_relations":    "Состав прибора",
    "component_relations": "Входимость",
    "extra":               "Дополнительные поля",
    "attachments":         "Вложения",
}

MODELS_MAP = {
    "DeviceTemplate": DeviceTemplate,
    "ComponentTemplate": ComponentTemplate,
    "PassportTemplate": PassportTemplate,
}

SCHEMA_BUILDERS = {
    "device": device_meta_fields,
    "component": component_meta_fields,
}


def field_label(model: Any, field_name: str) -> str:
    return str(model._meta.get_field(field_name).verbose_name)


def _col_from_field(model: Any, field_name: str, width: str, col_type: str = "text", **extra: Any) -> Dict[str, Any]:
    field = model._meta.get_field(field_name)

    default_val: Any = ""
    if field.default is not NOT_PROVIDED and not callable(field.default):
        default_val = field.default

    col: Dict[str, Any] = {
        "key": field_name,
        "title": str(field.verbose_name),
        "width": width,
        "type": col_type,
        "default": default_val,
    }
    max_len = getattr(field, "max_length", None)
    if max_len:
        col["maxLength"] = max_len
    col.update(extra)
    return col


def get_passport_row_keys() -> List[str]:
    """Возвращает список всех ключей колонок таблицы паспорта из схемы."""
    keys: List[str] = []
    for col in build_table_schemas()["passport"]:
        keys.append(col["key"])
    return keys

def _build_role_options() -> List[Dict[str, str]]:
    """Читает отфильтрованные choices из поля responsible_role модели PassportTemplateRow."""
    field = PassportTemplateRow._meta.get_field("responsible_role")
    options: List[Dict[str, str]] = []
    for code, label in field.get_filtered_choices():
        options.append({"value": code, "label": label})
    return options

def build_table_schemas() -> Dict[str, List[Dict[str, Any]]]:
    widths = [6, 15, 49, 15, 15]

    return {
        "passport": [
            _col_from_field(PassportTemplateRow, "order", f"{widths[0]}%", "textarea"),
            _col_from_field(PassportTemplateRow, "operation", f"{widths[1]}%", "select", options=OPERATION_NAMES_FOR_PASSPORT),
            _col_from_field(PassportTemplateRow, "content", f"{widths[2]}%", "textarea"),
            _col_from_field(PassportTemplateRow, "norm", f"{widths[3]}%", "text"),
            _col_from_field(PassportTemplateRow, "responsible_role", f"{widths[4]}%", "select", options=_build_role_options()),
        ],
        "device_relations": [
            {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
            {"key": "category_display", "title": field_label(ComponentTemplate, "category"), "width": f"{widths[1]}%", "type": "readonly"},
            {"key": "id", "title": "Наименование", "width": f"{widths[2]+widths[3]+widths[4]}%", "type": "select"},
        ],
        "component_relations": [
            {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
            {"key": "category_display", "title": field_label(DeviceTemplate, "category"), "width": f"{widths[1]}%", "type": "readonly"},
            {"key": "id", "title": "Наименование", "width": f"{widths[2]+widths[3]+widths[4]}%", "type": "select"},
        ],
         "extra": [
            {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
            _col_from_field(PassportTemplateExtraField, "name", f"{widths[1]}%", "textarea"),
            _col_from_field(PassportTemplateExtraField, "default_value", f"{widths[2]+widths[3]+widths[4]}%", "textarea"),
        ],
        "attachments": [
            {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
            _col_from_field(PassportAttachment,"attach_type", f"{widths[1]}%", "select", options=get_sources()["DOC_TYPE_CHOICES"], ),
            _col_from_field(PassportAttachment, "url", f"{widths[2]}%", "filedialog"),
            _col_from_field(PassportAttachment, "note", f"{widths[3]+widths[4]}%", "textarea"),
        ],
    }


def enrich_fields(fields_schema: List[Dict[str, Any]], sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        model = MODELS_MAP.get(field["target"])

        if "title" not in field and model:
            if field["key"].endswith("_id"):
                model_field_name = field["key"][:-3]
            else:
                model_field_name = field["key"]
            try:
                field["title"] = field_label(model, model_field_name)
            except Exception:
                field["title"] = field["key"]

        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]

        if model and field.get("type") == "text":
            try:
                max_len = getattr(model._meta.get_field(field["key"]), "max_length", None)
                if max_len:
                    field["maxLength"] = max_len
            except Exception:
                pass

        enriched.append(field)
    return enriched


def _serialize_relations(queryset: Any) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for item in queryset:
        result.append({
            "id": item.id,
            "category_display": item.get_category_display(),
            "subcategory_display": item.get_subcategory_display(),
            "short_name": item.short_name,
            "designation": item.designation,
        })
    return result


def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError("Неверный тип объекта")

    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    values: Dict[str, str] = {}
    for f in fields:
        values[f["key"]] = ""

    return {
        "fields": fields,
        "values": values,
        "sources": sources,
    }


def get_template_details(device_id: Any = None, component_id: Any = None) -> Dict[str, Any]:
    if device_id:
        obj_type = "device"
        try:
            obj = DeviceTemplate.objects.select_related("passport_template").get(id=device_id)
        except DeviceTemplate.DoesNotExist:
            raise NotFoundError(f"Прибор с ID {device_id} не найден")
    elif component_id:
        obj_type = "component"
        try:
            obj = ComponentTemplate.objects.select_related("passport_template").get(id=component_id)
        except ComponentTemplate.DoesNotExist:
            raise NotFoundError(f"Компонент с ID {component_id} не найден")
    else:
        raise ValidationError("Не указан ID объекта")

    tpl = obj.passport_template
    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    values = extract_values(fields, obj, related_obj=tpl, related_target="PassportTemplate")


    if obj_type == "device":
        relations_title = SECTION_TITLES["device_relations"]
        relations_key = "device_relations"
        relations = _serialize_relations(
            obj.components.all().order_by("category", "subcategory", "short_name")
        )
        available_relations = _serialize_relations(
            ComponentTemplate.objects.all().order_by("category", "subcategory", "short_name")
        )
    else:
        relations_title = SECTION_TITLES["component_relations"]
        relations_key = "component_relations"
        relations = _serialize_relations(
            obj.device_templates.all().order_by("category", "subcategory", "short_name")
        )
        available_relations = _serialize_relations(
            DeviceTemplate.objects.all().order_by("category", "subcategory", "short_name")
        )

    row_keys = get_passport_row_keys()
    rows_data: List[Dict[str, Any]] = []
    if tpl:
        for r in tpl.rows.all():
            row_item: Dict[str, Any] = {"id": r.id}
            for key in row_keys:
                row_item[key] = getattr(r, key, "")
            rows_data.append(row_item)

    extra_rows_data: List[Dict[str, Any]] = []
    if tpl:
        for item in tpl.extra_fields.all():
            extra_rows_data.append({
                "id": item.id,
                "name": item.name,
                "default_value": item.default_value,
            })
    attachments_data: List[Dict[str, Any]] = []

    if tpl:
        for a in tpl.attachments.all().order_by("attach_type", "id"):
            attachments_data.append({
                "id":          a.id,
                "attach_type": a.attach_type,
                "url":         a.url,
                "note":        a.note,
            })
    return {
        "object_type": obj_type,
        "object_id": obj.id,
        "template_id": tpl.id if tpl else None,
        "panel_title": obj.short_name or obj.designation,
        "passport_section_title": SECTION_TITLES["passport"],
        "relations_section_title": relations_title,
        "relations_schema_key": relations_key,
        "table_schemas": build_table_schemas(),
        "fields": fields,
        "values": values,
        "rows": rows_data,
        "relations": relations,
        "available_relations": available_relations,
        "sources": sources,
        "extra_section_title": SECTION_TITLES["extra"],
        "extra_rows": extra_rows_data,
        "attachments_section_title": SECTION_TITLES["attachments"],
        "attachments": attachments_data,
    }
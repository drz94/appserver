"""Чтение схем, паспортов и связей (только SELECT-операции)."""

from typing import Any, Dict, List

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.schema import extract_values
from core_editor.tables import enrich_table_schemas, extract_tables
from passport_manager.form_schema import component_meta_fields, device_meta_fields
from passport_manager.models import ComponentTemplate, DeviceTemplate
from passport_manager.services.sources import get_sources
from passport_manager.table_schema import passport_tables_schema

MODELS_MAP = {
    "DeviceTemplate": DeviceTemplate,
    "ComponentTemplate": ComponentTemplate,
    "PassportTemplate": None,
}

SCHEMA_BUILDERS = {
    "device": device_meta_fields,
    "component": component_meta_fields,
}


def field_label(model: Any, field_name: str) -> str:
    return str(model._meta.get_field(field_name).verbose_name)


def build_relation_schemas() -> Dict[str, Dict[str, Any]]:
    """Схемы таблиц связей M2M (Состав прибора / Входимость)."""
    widths = [6, 15, 79]

    return {
        "device_relations": {
            "title": "Состав прибора",
            "ui": {
                "emptyText": "В состав прибора пока не добавлены компоненты.",
                "mergeByKey": "category_display",
                "mergeColumns": ["category_display"],
            },
            "columns": [
                {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
                {
                    "key": "category_display",
                    "title": field_label(ComponentTemplate, "category"),
                    "width": f"{widths[1]}%",
                    "type": "readonly",
                },
                {"key": "id", "title": "Наименование", "width": f"{widths[2]}%", "type": "select"},
            ],
        },
        "component_relations": {
            "title": "Входимость",
            "ui": {
                "emptyText": "Компонент пока не входит ни в один прибор.",
                "mergeByKey": "category_display",
                "mergeColumns": ["category_display"],
            },
            "columns": [
                {"key": "order", "title": "№", "width": f"{widths[0]}%", "type": "order"},
                {
                    "key": "category_display",
                    "title": field_label(DeviceTemplate, "category"),
                    "width": f"{widths[1]}%",
                    "type": "readonly",
                },
                {"key": "id", "title": "Наименование", "width": f"{widths[2]}%", "type": "select"},
            ],
        },
    }


def enrich_fields(fields_schema: List[Dict[str, Any]], sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    from passport_manager.models import PassportTemplate

    models_lookup = {
        "DeviceTemplate": DeviceTemplate,
        "ComponentTemplate": ComponentTemplate,
        "PassportTemplate": PassportTemplate,
    }

    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        model = models_lookup.get(field["target"])

        if "title" not in field and model:
            model_field_name = field["key"][:-3] if field["key"].endswith("_id") else field["key"]
            try:
                field["title"] = field_label(model, model_field_name)
            except Exception:
                field["title"] = field["key"]

        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]

        if model and field.get("type") in ("text", "string"):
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
    values = {f["key"]: "" for f in fields}

    return {
        "fields": fields,
        "values": values,
        "sources": sources,
    }

def _build_panel_title(obj, obj_type: str) -> str:

    short = obj.short_name or obj.designation
    subcategory = obj.get_subcategory_display() or ""
    designation = obj.designation or ""
    denotation = getattr(obj, "denotation", "") or "" 

    base = f"{short} [{designation}]" if short and designation else (short or designation)

    parts = [subcategory]
    if denotation and denotation != designation:
        parts.append(denotation)
    parts.append(base)

    return " ".join(p for p in parts if p)
    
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
        relations_key = "device_relations"
        relations = _serialize_relations(
            obj.components.all().order_by("category", "subcategory", "short_name")
        )
        available_relations = _serialize_relations(
            ComponentTemplate.objects.all().order_by("category", "subcategory", "short_name")
        )
    else:
        relations_key = "component_relations"
        relations = _serialize_relations(
            obj.device_templates.all().order_by("category", "subcategory", "short_name")
        )
        available_relations = _serialize_relations(
            DeviceTemplate.objects.all().order_by("category", "subcategory", "short_name")
        )

    tables_spec = passport_tables_schema()
    table_schemas = {
        **enrich_table_schemas(tables_spec, sources),
        **build_relation_schemas(),
    }

    return {
        "object_type": obj_type,
        "object_id": obj.id,
        "template_id": tpl.id if tpl else None,
        "panel_title": _build_panel_title(obj, obj_type),
        "fields": fields,
        "values": values,
        "tables": extract_tables(tpl, tables_spec),
        "table_schemas": table_schemas,
        "relations": relations,
        "available_relations": available_relations,
        "relations_schema_key": relations_key,
        "sources": sources,
    }
"""Схемы полей карточки шаблона и модалки создания (только чтение)."""
from typing import Any, Dict, List

from core_editor.exceptions import ValidationError
from core_editor.schema import apply_date_limits
from passport_manager.form_schema import component_meta_fields, device_meta_fields
from passport_manager.models import ComponentTemplate, DeviceTemplate, PassportTemplate
from passport_manager.services.sources import get_sources

SCHEMA_BUILDERS = {"device": device_meta_fields, "component": component_meta_fields}

_MODELS = {
    "DeviceTemplate": DeviceTemplate,
    "ComponentTemplate": ComponentTemplate,
    "PassportTemplate": PassportTemplate,
}


def field_label(model: Any, field_name: str) -> str:
    return str(model._meta.get_field(field_name).verbose_name)


def enrich_fields(fields_schema: List[Dict[str, Any]],
                  sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        model = _MODELS.get(field.get("target"))
        if "title" not in field and model:
            name = field["key"][:-3] if field["key"].endswith("_id") else field["key"]
            try:
                field["title"] = field_label(model, name)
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


def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError("Неверный тип объекта")
    sources = get_sources()
    fields = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
    return {"fields": fields, "values": {f["key"]: "" for f in fields}, "sources": sources}
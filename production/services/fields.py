"""Схемы полей карточки экземпляра и модалки создания (только чтение)."""
from typing import Any, Dict, List

from core_editor.exceptions import ValidationError
from core_editor.schema import apply_date_limits
from production.form_schema import component_instance_fields, device_instance_fields
from production.services.sources import get_sources

SCHEMA_BUILDERS = {
    "device":    device_instance_fields,
    "component": component_instance_fields,
}


def enrich_fields(fields_schema: List[Dict[str, Any]],
                  sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Подмешивает `options` в поля по ключу `source` из реестра `sources`."""
    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]
        enriched.append(field)
    return enriched


def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    """Схема полей для модалки создания (пустые значения)."""
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError("Неверный тип объекта")
    sources = get_sources()
    fields = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
    values = {f["key"]: "" for f in fields}
    return {"fields": fields, "values": values, "sources": sources}
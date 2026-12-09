"""Полная карточка шаблона: поля, значения, таблицы, связи (только чтение)."""
from typing import Any, Dict

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.schema import apply_date_limits, extract_values
from core_editor.tables import enrich_table_schemas
from passport_manager.models import ComponentTemplate, DeviceTemplate
from passport_manager.services.fields import SCHEMA_BUILDERS, enrich_fields
from passport_manager.services.relations import (
    available_composition_options, build_relation_schemas,
    component_membership_payload, serialize_device_composition,
)
from passport_manager.services.sources import get_sources
from passport_manager.services.template_tables import extract_template_tables
from passport_manager.services.ui import panel_title
from passport_manager.table_schema import passport_tables_schema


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
    fields = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
    values = extract_values(fields, obj, related_obj=tpl, related_target="PassportTemplate")

    if obj_type == "device":
        relations_key = "device_relations"
        relations = serialize_device_composition(obj)
        available = available_composition_options(exclude_device_id=obj.id)
    else:
        relations_key = "component_relations"
        relations, available = component_membership_payload(obj)

    tables_spec = passport_tables_schema()
    return {
        "object_type": obj_type,
        "object_id": obj.id,
        "template_id": tpl.id if tpl else None,
        "panel_title": panel_title(obj, obj_type),
        "fields": fields,
        "values": values,
        "tables": extract_template_tables(tpl, tables_spec),
        "table_schemas": {**enrich_table_schemas(tables_spec, sources),
                          **build_relation_schemas(sources)},
        "relations": relations,
        "available_relations": available,
        "relations_schema_key": relations_key,
        "sources": sources,
    }
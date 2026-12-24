"""Полная карточка экземпляра: поля, значения, таблицы, связи (только чтение)."""
from typing import Any, Dict

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.schema import apply_date_limits, extract_values
from core_editor.tables import enrich_table_schemas
from production.models import ComponentInstance, DeviceInstance
from production.services.fields import SCHEMA_BUILDERS, enrich_fields
from production.services.tables import extract_instance_tables
from production.services.relations import (
    build_relation_schemas, component_relations_payload, device_relations_payload,
)
from production.services.sources import get_sources
from production.table_schema import production_tables_schema
from production.services.ui import panel_title
from production.services.factory import passport_is_outdated
from django.db.models import Max


def get_instance_details(device_id: Any = None, component_id: Any = None) -> Dict[str, Any]:
    if device_id:
        obj_type = "device"
        try:
            obj = (DeviceInstance.objects
                   .select_related("template__passport_template").get(id=device_id))
        except DeviceInstance.DoesNotExist:
            raise NotFoundError(f"Прибор с ID {device_id} не найден")
    elif component_id:
        obj_type = "component"
        try:
            obj = (ComponentInstance.objects
                   .select_related("template__passport_template").get(id=component_id))
        except ComponentInstance.DoesNotExist:
            raise NotFoundError(f"Компонент с ID {component_id} не найден")
    else:
        raise ValidationError("Не указан ID изделия")

    tpl = obj.template
    # select_related("template"): passport.template.version ниже не дёрнет БД ещё раз
    passport = obj.passports.select_related("template").order_by("-id").first()
    sources = get_sources()
    fields = apply_date_limits([
        f for f in enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
        if not f.get("create_only")
    ])
    values = extract_values(fields, obj, related_obj=tpl, related_target="template")
    values["template_id"] = obj.template_id   # нужно клиенту для revealInTree
    values["last_operation_date"] = None
    if passport:
        agg = passport.rows.aggregate(exec_max=Max("executor_date"), btk_max=Max("btk_date"))
        dates = [d for d in (agg["exec_max"], agg["btk_max"]) if d]
        if dates:
            values["last_operation_date"] = max(dates).isoformat()

    # Флаг устаревшей версии паспорта: снапшот против актуальной версии шаблона.
    # Именно в values (per-instance), а не в table_schemas.ui: схемы общие
    # на страницу через pageData — флаг затечёт на соседние карточки.
    values["passport_outdated"] = bool(
        passport and passport.template
        and passport.template_version != passport.template.version
    )

    tables_spec = production_tables_schema(obj_type)
    table_schemas = {
        **enrich_table_schemas(tables_spec, sources),
        **build_relation_schemas(sources),
    }
    if obj_type == "device":
        relations_key = "device_relations"
        rel = device_relations_payload(obj)
        table_schemas["device_relations"] = rel["schema"]
    else:
        relations_key = "component_relations"
        rel = component_relations_payload(obj)

    return {
        "object_type": obj_type,
        "object_id": obj.id,
        "panel_title": panel_title(obj, obj_type),
        "fields": fields,
        "values": values,
        "tables": extract_instance_tables(obj, passport, tables_spec),
        "table_schemas": table_schemas,
        "relations": rel["relations"],
        "available_relations": rel["available_relations"],
        "relations_schema_key": relations_key,
        "passport_outdated": passport_is_outdated(passport, obj),
        "sources": sources,
    }
"""Чтение карточек экземпляров, рабочих паспортов и связей в производстве."""
from typing import Any, Dict, List

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.schema import extract_values
from core_editor.tables import enrich_table_schemas, extract_tables
from production.form_schema import component_instance_fields, device_instance_fields
from production.models import ComponentInstance, DeviceInstance
from production.services.sources import get_sources
from production.table_schema import production_tables_schema

SCHEMA_BUILDERS = {
    "device": device_instance_fields,
    "component": component_instance_fields,
}

def build_relation_schemas() -> Dict[str, Dict[str, Any]]:
    return {
        "device_relations": {
            "title": "Установленные компоненты",
            "ui": {
                "emptyText": "В прибор пока не установлены компоненты.",
                "mergeByKey": "category_display",
                "mergeColumns": ["category_display"],
            },
            "columns": [
                {"key": "order", "title": "№", "width": "6%", "type": "order"},
                {"key": "category_display", "title": "Категория", "width": "24%", "type": "readonly"},
                {"key": "id", "title": "Компонент (зав. №)", "width": "70%", "type": "select"},
            ],
        },
        "component_relations": {
            "title": "Входит в состав прибора",
            "ui": {
                "emptyText": "Компонент пока не установлен ни в один прибор.",
                "mergeByKey": "category_display",
                "mergeColumns": ["category_display"],
                "readonly": True,
            },
            "columns": [
                {"key": "order", "title": "№", "width": "6%", "type": "order"},
                {"key": "category_display", "title": "Категория", "width": "24%", "type": "readonly"},
                {"key": "id", "title": "Прибор (зав. №)", "width": "70%", "type": "select"},
            ],
        },
    }


def enrich_fields(fields_schema: List[Dict[str, Any]], sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]
        enriched.append(field)
    return enriched


def _serialize_instances(queryset: Any) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for item in queryset:
        tpl = item.template
        short = tpl.short_name or tpl.designation
        result.append({
            "id": item.id,
            "category_display": tpl.get_category_display(),
            "subcategory_display": tpl.get_subcategory_display(),
            "short_name": f"{short} зав. №{item.serial_number}",
            "designation": tpl.designation,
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


def extract_instance_tables(obj: Any, passport: Any, tables_spec: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Собирает таблицы из разных владельцев (рабочий паспорт, сам прибор, шаблон паспорта)."""
    tpl_passport = getattr(obj.template, "passport_template", None)
    owners_map = {
        "passport": passport,
        "instance": obj,
        "template_passport": tpl_passport,
    }

    result: Dict[str, List[Dict[str, Any]]] = {}
    for spec in tables_spec:
        owner_obj = owners_map.get(spec.get("owner", "passport"))
        extracted = extract_tables(owner_obj, [spec])
        result[spec["key"]] = extracted[spec["key"]]
    return result
    
def _panel_title(obj: Any, obj_type: str) -> str:
    """Заголовок правой панели — по подкатегории (ОИУС / Катушка / ...)."""
    tpl = obj.template
    short = tpl.short_name or tpl.designation
    subcategory = tpl.get_subcategory_display() or tpl.subcategory

    if not subcategory:
        subcategory = "Прибор" if obj_type == "device" else "Компонент"

    return f"{subcategory} {short} [{tpl.designation}] №{obj.serial_number}"

def get_instance_details(device_id: Any = None, component_id: Any = None) -> Dict[str, Any]:
    if device_id:
        obj_type = "device"
        try:
            obj = DeviceInstance.objects.select_related("template__passport_template").get(id=device_id)
        except DeviceInstance.DoesNotExist:
            raise NotFoundError(f"Прибор с ID {device_id} не найден")
    elif component_id:
        obj_type = "component"
        try:
            obj = ComponentInstance.objects.select_related("template__passport_template").get(id=component_id)
        except ComponentInstance.DoesNotExist:
            raise NotFoundError(f"Компонент с ID {component_id} не найден")
    else:
        raise ValidationError("Не указан ID изделия")

    tpl = obj.template
    passport = obj.passports.order_by("-id").first()
    sources = get_sources()

    # В карточке просмотра убираем поля, предназначенные только для модалки создания
    fields = [
        f for f in enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
        if not f.get("create_only")
    ]
    values = extract_values(fields, obj, related_obj=tpl, related_target="template")

    if obj_type == "device":
        relations_key = "device_relations"
        relations = _serialize_instances(
            obj.components.select_related("template").order_by("template__category", "template__short_name", "serial_number")
        )
        available_relations = _serialize_instances(
            ComponentInstance.objects.select_related("template").order_by("template__category", "template__short_name", "serial_number")
        )
        type_label = "Прибор"
    else:
        relations_key = "component_relations"
        relations = _serialize_instances(
            obj.deviceinstance_set.select_related("template").order_by("template__category", "template__short_name", "serial_number")
        )
        available_relations = []
        type_label = "Компонент"

    tables_spec = production_tables_schema(obj_type)
    table_schemas = {
        **enrich_table_schemas(tables_spec, sources),
        **build_relation_schemas(),
    }

    return {
        "object_type": obj_type,
        "object_id": obj.id,
        "panel_title": _panel_title(obj, obj_type),
        "fields": fields,
        "values": values,
        "tables": extract_instance_tables(obj, passport, tables_spec),
        "table_schemas": table_schemas,
        "relations": relations,
        "available_relations": available_relations,
        "relations_schema_key": relations_key,
        "sources": sources,
    }

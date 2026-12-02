"""Чтение схем, паспортов и связей (только SELECT-операции)."""

from typing import Any, Dict, List

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.relations import composition_relation_schema, serialize_composition_item
from core_editor.schema import apply_date_limits, extract_values
from core_editor.tables import enrich_table_schemas, extract_tables
from passport_manager.constants import COMPONENT_CATEGORY_CHOICES, DEVICE_CATEGORY_CHOICES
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


# Колонка количества — есть только в составе прибора (шаблонная норма).
QTY_COLUMN = {
    "key": "qty", "title": "Кол-во", "type": "integer",
    "default": 1, "min": 1, "width": "8%",
}

# Карта «категория → тип объекта»: по ней фронт понимает, какую карточку
# создавать из строки состава (прибор или компонент).
CATEGORY_KINDS = {
    **{code: "device"    for code, _ in DEVICE_CATEGORY_CHOICES},
    **{code: "component" for code, _ in COMPONENT_CATEGORY_CHOICES},
}



def build_relation_schemas(sources: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {
        # Состав прибора смешанный: компоненты И приборы (БЧЭ ← ОИУС)
        "device_relations": composition_relation_schema(
            title="Состав прибора",
            empty_text="В состав прибора пока не добавлены компоненты или приборы.",
            cat_options=sources.get("COMPOSITION_CATEGORY_CHOICES", []),
            subcat_options=sources.get("COMPOSITION_SUBCATEGORY_CHOICES", []),
            extra_columns=[QTY_COLUMN],
            allowCreate=True,
            categoryKinds=CATEGORY_KINDS,
        ),
        # Компонент может входить только в приборы
        "component_relations": composition_relation_schema(
            title="Входимость",
            empty_text="Компонент пока не входит ни в один прибор.",
            cat_options=sources.get("DEVICE_CATEGORY_CHOICES", []),
            subcat_options=sources.get("DEVICE_SUBCATEGORY_CHOICES", []),
            allowCreate=True,
            categoryKinds=CATEGORY_KINDS,
        ),
    }


def serialize_device_composition(obj: DeviceTemplate) -> List[Dict[str, Any]]:
    """Прямой состав прибора-шаблона: компоненты + приборы, с количеством."""
    rows = [
        serialize_composition_item("component", link.component, link.qty)
        for link in obj.template_component_links.select_related("component")
    ]
    rows += [
        serialize_composition_item("device", link.subdevice, link.qty)
        for link in obj.subdevice_links.select_related("subdevice")
    ]
    rows.sort(key=lambda r: (r["category"], r["subcategory"], r["label"]))
    return rows


def available_composition_options(exclude_device_id: Any = None) -> List[Dict[str, Any]]:
    """Всё, что можно положить в состав прибора: компоненты и приборы (кроме себя)."""
    options = [
        serialize_composition_item("component", c)
        for c in ComponentTemplate.objects.all().order_by("category", "subcategory", "short_name")
    ]
    devices_qs = DeviceTemplate.objects.all().order_by("category", "subcategory", "short_name")
    if exclude_device_id:
        devices_qs = devices_qs.exclude(id=exclude_device_id)
    options += [serialize_composition_item("device", d) for d in devices_qs]
    return options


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


def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError("Неверный тип объекта")

    sources = get_sources()
    fields = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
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
    fields = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
    values = extract_values(fields, obj, related_obj=tpl, related_target="PassportTemplate")

    if obj_type == "device":
        relations_key = "device_relations"
        relations = serialize_device_composition(obj)
        available_relations = available_composition_options(exclude_device_id=obj.id)
    else:
        relations_key = "component_relations"
        relations = [
            serialize_composition_item("device", link.device, link.qty)
            for link in obj.template_device_links.select_related("device")
        ]
        available_relations = [
            serialize_composition_item("device", d)
            for d in DeviceTemplate.objects.all().order_by("category", "subcategory", "short_name")
        ]

    tables_spec = passport_tables_schema()
    table_schemas = {
        **enrich_table_schemas(tables_spec, sources),
        **build_relation_schemas(sources),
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
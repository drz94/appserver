"""Чтение карточек экземпляров, рабочих паспортов и связей в производстве."""
from typing import Any, Dict, List

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.relations import (
    attach_parent_category,
    composition_relation_schema,
)
from core_editor.schema import apply_date_limits, extract_values
from core_editor.tables import enrich_table_schemas, extract_tables
from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
)
from production.form_schema import component_instance_fields, device_instance_fields
from production.models import ComponentInstance, DeviceInstance
from production.services.sources import get_sources
from production.table_schema import production_tables_schema

# Состав прибора смешанный: категории/подкатегории и компонентов, и приборов
COMPOSITION_CATEGORY_CHOICES_ALL = DEVICE_CATEGORY_CHOICES + COMPONENT_CATEGORY_CHOICES
COMPOSITION_SUBCATEGORY_CHOICES_ALL = DEVICE_SUBCATEGORY_CHOICES + COMPONENT_SUBCATEGORY_CHOICES
COMPOSITION_SUBCAT_MAP = {
    **DEVICE_SUBCATEGORIES_BY_CATEGORY,
    **COMPONENT_SUBCATEGORIES_BY_CATEGORY,
}

SCHEMA_BUILDERS = {
    "device":    device_instance_fields,
    "component": component_instance_fields,
}

COMPONENT_LINK_STATUS_OPTIONS = [
    {"value": "installed", "label": "Установлен"},
    {"value": "removed",   "label": "Снят"},
]

STATUS_EXTRA_COL = [
    {
        "key":     "status",
        "title":   "Статус",
        "width":   "16%",
        "type":    "select",
        "options": COMPONENT_LINK_STATUS_OPTIONS,
        "default": "installed",
    }
]


# ---------------------------------------------------------------------------
# Схемы связей (Состав прибора / Входимость)
# ---------------------------------------------------------------------------

def build_relation_schemas(sources: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {
        # Состав прибора: компоненты И входящие приборы (БЧЭ ← ОИУС)
        "device_relations": composition_relation_schema(
            title="Состав прибора",
            empty_text="В прибор пока не установлены компоненты или приборы.",
            cat_options=sources.get("INSTANCE_COMPONENT_CATEGORY_CHOICES", []),
            subcat_options=sources.get("INSTANCE_COMPONENT_SUBCATEGORY_CHOICES", []),
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
        ),
        # Компонент: в какие приборы установлен (только чтение)
        "component_relations": composition_relation_schema(
            title="Входит в состав прибора",
            empty_text="Компонент пока не установлен ни в один прибор.",
            cat_options=sources.get("INSTANCE_DEVICE_CATEGORY_CHOICES", []),
            subcat_options=sources.get("INSTANCE_DEVICE_SUBCATEGORY_CHOICES", []),
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
            readonly=True,
        ),
        # Прибор: в какие приборы установлен сам (только чтение)
        "device_parent_relations": composition_relation_schema(
            title="Входит в состав",
            empty_text="Прибор пока не установлен ни в один прибор.",
            cat_options=sources.get("INSTANCE_DEVICE_CATEGORY_CHOICES", []),
            subcat_options=sources.get("INSTANCE_DEVICE_SUBCATEGORY_CHOICES", []),
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
            readonly=True,
        ),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def enrich_fields(
    fields_schema: List[Dict[str, Any]],
    sources: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Подмешивает `options` в поля по ключу `source` из реестра `sources`."""
    enriched: List[Dict[str, Any]] = []

    for raw_field in fields_schema:
        field = dict(raw_field)
        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]
        enriched.append(field)

    return enriched


def extract_instance_tables(
    obj: Any,
    passport: Any,
    tables_spec: List[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Собирает таблицы из разных владельцев (рабочий паспорт, сам прибор, шаблон паспорта)."""
    tpl_passport = getattr(obj.template, "passport_template", None)

    owners_map = {
        "passport":          passport,
        "instance":          obj,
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
    tpl   = obj.template
    short = tpl.short_name or tpl.designation
    subcategory = tpl.get_subcategory_display() or tpl.subcategory

    if not subcategory:
        subcategory = "Прибор" if obj_type == "device" else "Компонент"

    return f"{subcategory} {short} [{tpl.designation}] №{obj.serial_number}"


def _serialize_instance_row(item: Any, status: str = "", kind: str = "") -> Dict[str, Any]:
    """Строка таблицы связей. kind — 'component' | 'device' (у экземпляров id пересекаются)."""
    tpl   = item.template
    short = tpl.short_name or tpl.designation
    row = {
        "kind":                kind,
        "id":                  item.id,
        "category":            tpl.category or "",
        "category_display":    tpl.get_category_display(),
        "subcategory":         tpl.subcategory or "",
        "subcategory_display": tpl.get_subcategory_display(),
        "label":               f"{short} зав. №{item.serial_number}",
    }
    if status:
        row["status"] = status
    return row


# ---------------------------------------------------------------------------
# Публичные API
# ---------------------------------------------------------------------------

def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    """Схема полей для модалки создания (пустые значения)."""
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError("Неверный тип объекта")

    sources = get_sources()
    fields  = apply_date_limits(enrich_fields(SCHEMA_BUILDERS[obj_type](), sources))
    values  = {f["key"]: "" for f in fields}

    return {
        "fields":  fields,
        "values":  values,
        "sources": sources,
    }


def get_instance_details(
    device_id: Any = None,
    component_id: Any = None,
) -> Dict[str, Any]:
    """Полная карточка экземпляра: поля, значения, таблицы, связи."""
    if device_id:
        obj_type = "device"
        try:
            obj = (
                DeviceInstance.objects
                .select_related("template__passport_template")
                .get(id=device_id)
            )
        except DeviceInstance.DoesNotExist:
            raise NotFoundError(f"Прибор с ID {device_id} не найден")
    elif component_id:
        obj_type = "component"
        try:
            obj = (
                ComponentInstance.objects
                .select_related("template__passport_template")
                .get(id=component_id)
            )
        except ComponentInstance.DoesNotExist:
            raise NotFoundError(f"Компонент с ID {component_id} не найден")
    else:
        raise ValidationError("Не указан ID изделия")

    tpl      = obj.template
    passport = obj.passports.order_by("-id").first()
    sources  = get_sources()

    fields = apply_date_limits([
        f for f in enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
        if not f.get("create_only")
    ])
    values = extract_values(fields, obj, related_obj=tpl, related_target="template")

    tables_spec   = production_tables_schema(obj_type)
    table_schemas = {
        **enrich_table_schemas(tables_spec, sources),
        **build_relation_schemas(sources),
    }

    if obj_type == "device":
        relations_key = "device_relations"

        # Прямой состав: компоненты и входящие приборы одной таблицей
        links = (
            obj.component_links
            .select_related("component__template", "subdevice__template")
            .order_by("id")
        )
        relations = []
        for link in links:
            if link.component_id:
                relations.append(_serialize_instance_row(link.component, link.status, "component"))
            elif link.subdevice_id:
                relations.append(_serialize_instance_row(link.subdevice, link.status, "device"))

        # Куда установлен сам прибор (только чтение, отдельная секция)
        parent_relations = [
            _serialize_instance_row(link.device, link.status, "device")
            for link in obj.installed_in_links.select_related("device__template").order_by("id")
        ]

        comp_tpl_ids = list(obj.template.components.values_list("id", flat=True))
        sub_tpl_ids  = list(obj.template.subdevices.values_list("id", flat=True))

        available_relations = [
            _serialize_instance_row(c, kind="component")
            for c in ComponentInstance.objects
                .select_related("template")
                .filter(template_id__in=comp_tpl_ids)
                .order_by("template__category", "template__short_name", "serial_number")
        ]
        available_relations += [
            _serialize_instance_row(d, kind="device")
            for d in DeviceInstance.objects
                .select_related("template")
                .filter(template_id__in=sub_tpl_ids)
                .exclude(id=obj.id)
                .order_by("template__category", "template__short_name", "serial_number")
        ]

        # Сужаем категории/подкатегории до фактического состава шаблона
        allowed_tpls = list(obj.template.components.all()) + list(obj.template.subdevices.all())
        allowed_cats = {t.category for t in allowed_tpls}
        allowed_subs = {t.subcategory for t in allowed_tpls}

        dev_cat_options = [
            {"value": val, "label": str(label)}
            for val, label in COMPOSITION_CATEGORY_CHOICES_ALL
            if val in allowed_cats
        ]
        dev_subcat_options = [
            item for item in attach_parent_category(
                COMPOSITION_SUBCATEGORY_CHOICES_ALL, COMPOSITION_SUBCAT_MAP
            )
            if item["value"] in allowed_subs
        ]

        table_schemas["device_relations"] = composition_relation_schema(
            title="Состав прибора",
            empty_text="В прибор пока не установлены компоненты или приборы.",
            cat_options=dev_cat_options,
            subcat_options=dev_subcat_options,
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
        )
    else:
        relations_key = "component_relations"
        links = obj.device_links.select_related("device__template").order_by("id")
        relations = [_serialize_instance_row(link.device, link.status, "device") for link in links]
        parent_relations = []
        available_relations = []

    return {
        "object_type":          obj_type,
        "object_id":            obj.id,
        "panel_title":          _panel_title(obj, obj_type),
        "fields":               fields,
        "values":               values,
        "tables":               extract_instance_tables(obj, passport, tables_spec),
        "table_schemas":        table_schemas,
        "relations":            relations,
        "parent_relations":     parent_relations,
        "available_relations":  available_relations,
        "relations_schema_key": relations_key,
        "sources":              sources,
    }
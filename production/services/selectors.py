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
from passport_manager.models import DeviceTemplateComponent, DeviceTemplateSubdevice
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
    # Состав прибора: компоненты И входящие приборы (БЧЭ ← ОИУС)
    device_relations = composition_relation_schema(
        title="Состав прибора",
        empty_text="В прибор пока не установлены компоненты или приборы.",
        cat_options=sources.get("INSTANCE_COMPONENT_CATEGORY_CHOICES", []),
        subcat_options=sources.get("INSTANCE_COMPONENT_SUBCATEGORY_CHOICES", []),
        extra_columns=STATUS_EXTRA_COL,
        allowDuplicates=True,
    )
    # Объединение одинаковых категорий (rowspan) в режиме просмотра,
    # как в конструкторской документации. Флаги ставим напрямую в ui,
    # а не через kwargs билдера — так не зависим от версии core_editor.
    device_relations["ui"]["mergeByKey"] = "category"
    device_relations["ui"]["mergeColumns"] = ["category"]

    # Входимость редактируется с карточки изделия (компонент → прибор,
    # прибор → прибор) и объединяет одинаковые категории, как состав.
    component_relations = composition_relation_schema(
        title="Входит в состав прибора",
        empty_text="Компонент пока не установлен ни в один прибор.",
        cat_options=sources.get("INSTANCE_DEVICE_CATEGORY_CHOICES", []),
        subcat_options=sources.get("INSTANCE_DEVICE_SUBCATEGORY_CHOICES", []),
        extra_columns=STATUS_EXTRA_COL,
        allowDuplicates=True,
    )
    component_relations["ui"]["mergeByKey"] = "category"
    component_relations["ui"]["mergeColumns"] = ["category"]

    device_parent_relations = composition_relation_schema(
        title="Входит в состав",
        empty_text="Прибор пока не установлен ни в один прибор.",
        cat_options=sources.get("INSTANCE_DEVICE_CATEGORY_CHOICES", []),
        subcat_options=sources.get("INSTANCE_DEVICE_SUBCATEGORY_CHOICES", []),
        extra_columns=STATUS_EXTRA_COL,
        allowDuplicates=True,
    )
    device_parent_relations["ui"]["mergeByKey"] = "category"
    device_parent_relations["ui"]["mergeColumns"] = ["category"]

    return {
        "device_relations": device_relations,
        # Компонент: в какие приборы установлен
        "component_relations": component_relations,
        # Прибор: в какие приборы установлен сам
        "device_parent_relations": device_parent_relations,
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


def serialize_completion(row: Any) -> Dict[str, Any]:
    """Отметки о выполнении строки паспорта (исполнитель + БТК)."""
    return {
        "responsible_role": row.responsible_role or "",
        "executor_id":      row.executor_id or "",
        "executor_date":    row.executor_date.isoformat() if row.executor_date else "",
        "actual":           row.actual or "",
        "is_ok":            bool(row.is_ok),
        "btk_id":           row.btk_id or "",
        "btk_date":         row.btk_date.isoformat() if row.btk_date else "",
        "btk_actual":       row.btk_actual or "",
        "btk_is_ok":        bool(row.btk_is_ok),
    }


def _attach_completion(parent: Any, spec: Dict[str, Any], rows: List[Dict[str, Any]]) -> None:
    """Подмешивает отметки о выполнении в сериализованные строки (ui.completion).

    Паспорт readonly и не уходит в replace_rows при сохранении — ID строк
    стабильны, отметки живут на самих строках PassportRow.
    """
    ids = [r["id"] for r in rows if isinstance(r.get("id"), int)]
    if not ids:
        return
    qs = getattr(parent, spec["related_name"]).filter(id__in=ids)
    marks = {r.id: serialize_completion(r) for r in qs}
    for row in rows:
        mark = marks.get(row.get("id"))
        if mark:
            row["completion"] = mark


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
        rows = extracted[spec["key"]]
        if owner_obj is not None and spec.get("ui", {}).get("completion"):
            _attach_completion(owner_obj, spec, rows)

        # ui.sortByChoices: показываем строки по алфавиту отображаемых
        # значений поля-справочника (хранение — как есть). Объединение
        # ячеек на фронте работает по соседним строкам, поэтому
        # сортировка обязана быть на чтении, а не в ORDER BY по коду.
        sort_field = spec.get("ui", {}).get("sortByChoices")
        if sort_field and rows:
            labels = dict(spec["model"]._meta.get_field(sort_field).choices or [])
            rows.sort(key=lambda r: (
                str(labels.get(r.get(sort_field), "")).lower(),
                r.get("id") or 0,
            ))

        result[spec["key"]] = rows

    return result


def _panel_title(obj: Any, obj_type: str) -> str:
    """Заголовок правой панели — по подкатегории (ОИУС / Катушка / ...)."""
    tpl   = obj.template
    short = tpl.short_name or tpl.designation
    subcategory = tpl.get_subcategory_display() or tpl.subcategory

    if not subcategory:
        subcategory = "Прибор" if obj_type == "device" else "Компонент"

    return f"{subcategory} {short} №{obj.serial_number} [{obj.get_status_display()}]"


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

        # По алфавиту: категория → подкатегория → наименование.
        # Объединение ячеек категории на фронте работает по соседним
        # строкам, поэтому сортировка обязана быть здесь, на чтении.
        relations.sort(key=lambda r: (
            (r.get("category_display") or "").lower(),
            (r.get("subcategory_display") or "").lower(),
            (r.get("label") or "").lower(),
        ))

        # Куда установлен сам прибор (отдельная секция, редактируемая)
        parent_relations = [
            _serialize_instance_row(link.device, link.status, "device")
            for link in obj.installed_in_links.select_related("device__template").order_by("id")
        ]
        # Сортировка как у состава — объединение категорий на фронте
        # работает по соседним строкам
        parent_relations.sort(key=lambda r: (
            (r.get("category_display") or "").lower(),
            (r.get("subcategory_display") or "").lower(),
            (r.get("label") or "").lower(),
        ))

        # Кандидаты в родители: приборы, чей шаблон включает шаблон этого прибора
        parent_tpl_ids = DeviceTemplateSubdevice.objects.filter(
            subdevice=obj.template,
        ).values_list("parent_id", flat=True)
        available_parent_relations = [
            _serialize_instance_row(d, kind="device")
            for d in DeviceInstance.objects
                .select_related("template")
                .filter(template_id__in=parent_tpl_ids)
                .exclude(id=obj.id)
                .order_by("template__category", "template__short_name", "serial_number")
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

        device_schema = composition_relation_schema(
            title="Состав прибора",
            empty_text="В прибор пока не установлены компоненты или приборы.",
            cat_options=dev_cat_options,
            subcat_options=dev_subcat_options,
            extra_columns=STATUS_EXTRA_COL,
            allowDuplicates=True,
        )
        # Объединение категорий (rowspan) — как в build_relation_schemas;
        # здесь схема пересобирается, поэтому флаги ставим заново
        device_schema["ui"]["mergeByKey"] = "category"
        device_schema["ui"]["mergeColumns"] = ["category"]
        table_schemas["device_relations"] = device_schema
    else:
        relations_key = "component_relations"
        links = obj.device_links.select_related("device__template").order_by("id")
        relations = [_serialize_instance_row(link.device, link.status, "device") for link in links]
        # Сортировка как у состава — объединение категорий на фронте
        # работает по соседним строкам
        relations.sort(key=lambda r: (
            (r.get("category_display") or "").lower(),
            (r.get("subcategory_display") or "").lower(),
            (r.get("label") or "").lower(),
        ))
        parent_relations = []
        available_parent_relations = []

        # Кандидаты в родители: приборы, чей шаблон включает шаблон этого компонента
        parent_tpl_ids = DeviceTemplateComponent.objects.filter(
            component=obj.template,
        ).values_list("device_id", flat=True)
        available_relations = [
            _serialize_instance_row(d, kind="device")
            for d in DeviceInstance.objects
                .select_related("template")
                .filter(template_id__in=parent_tpl_ids)
                .order_by("template__category", "template__short_name", "serial_number")
        ]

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
        "available_parent_relations": available_parent_relations,
        "relations_schema_key": relations_key,
        "sources":              sources,
    }
"""Чтение карточек экземпляров, рабочих паспортов и связей в производстве."""
from typing import Any, Dict, List
from django.db.models import Count
import re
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
from django.urls import reverse

from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
)
from production.form_schema import component_instance_fields, device_instance_fields
from production.models import ComponentInstance, DeviceInstance, PassportRow
from production.services.sources import get_sources
from production.table_schema import production_tables_schema
from production.constants import DEVICE_STATUS_CHOICES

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

def _natural_sort_key(s):
    return [int(text) if text.isdigit() else text.lower()
            for text in re.split(r'([0-9]+)', str(s or '').strip())]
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
        elif spec["key"] == "passport" and rows:
            rows.sort(key=lambda r: (
                _natural_sort_key(r.get("order")),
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
    # Поле template_id — create_only, в fields его нет, но клиенту оно нужно,
    # чтобы раскрывать дерево к изделию (revealInTree ищет ветку по шаблону)
    values["template_id"] = obj.template_id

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
    }# ---------------------------------------------------------------------------
# Главная страница (дашборд)
# ---------------------------------------------------------------------------
def _natural_sort_key(s):
    return [int(text) if text.isdigit() else text.lower()
            for text in re.split(r'([0-9]+)', s or '')]
def get_instance_cards(obj_type: str, template_id: int, year: str, sort_by: str = "serial") -> Dict[str, Any]:
    """Карточки экземпляров шаблона за год с поддержкой сортировки и прогресса."""
    if obj_type == "device":
        model, tpl_model, url_name = DeviceInstance, DeviceTemplate, "production:open_device"
    elif obj_type == "component":
        model, tpl_model, url_name = ComponentInstance, ComponentTemplate, "production:open_component"
    else:
        raise ValidationError("Неизвестный тип изделия")

    tpl = tpl_model.objects.filter(id=template_id).first()
    if not tpl:
        raise NotFoundError("Шаблон не найден")

    qs = model.objects.filter(template_id=tpl.id)
    if year and year != "none":
        qs = qs.filter(created_at__year=int(year))

    items = list(qs.only(
        "id", "serial_number", "status", "created_at", "updated_at", "status_changed_at",
    ))

    progress_data = {}
    last_op = {}
    last_executor = {}

    if items:
        inst_ids = [it.id for it in items]

        # 1. Считаем общее количество шагов
        total_rows = (
            PassportRow.objects
            .filter(**{f"{obj_type}_id__in": inst_ids})
            .values(f"{obj_type}_id")
            .annotate(total=Count("id"))
        )
        totals = {row[f"{obj_type}_id"]: row["total"] for row in total_rows}

        # 2. Одним запросом забираем выполненные строки (is_ok=True) с исполнителем
        done_rows = (
            PassportRow.objects
            .select_related("executor")
            .filter(is_ok=True, **{f"{obj_type}_id__in": inst_ids})
        )

        completed: Dict[int, int] = {}
        best: Dict[int, Any] = {}

        for row in done_rows:
            inst_id = getattr(row, f"{obj_type}_id")
            completed[inst_id] = completed.get(inst_id, 0) + 1

            key = _natural_sort_key(row.order)
            if inst_id not in best or key > best[inst_id]:
                best[inst_id] = key
                last_op[inst_id] = f"{row.operation} • {row.content}" if row.content else row.operation
                last_executor[inst_id] = str(row.executor) if row.executor else ""

        for it in items:
            tid = it.id
            t = totals.get(tid, 0)
            c = completed.get(tid, 0)
            progress_data[tid] = {
                "completed": c,
                "total": t,
                "ratio": c / t if t > 0 else 0.0,
            }

    # 3. Сортировка
    if sort_by == "progress":
        items.sort(key=lambda o: progress_data.get(o.id, {}).get("ratio", 0.0), reverse=True)
    elif sort_by == "operation":
        items.sort(key=lambda o: last_op.get(o.id, ""))
    elif sort_by == "date":
        items.sort(key=lambda o: (o.status_changed_at or o.updated_at or o.created_at), reverse=True)
    else:  # "serial" по умолчанию
        items.sort(key=lambda o: _natural_sort_key(o.serial_number))

    stats = {code: 0 for code, _ in DEVICE_STATUS_CHOICES}
    cards = []
    for it in items:
        if it.status in stats:
            stats[it.status] += 1
        changed = it.status_changed_at or it.updated_at or it.created_at
        prog = progress_data.get(it.id, {"completed": 0, "total": 0})

        cards.append({
            "id": it.id,
            "serial_number": it.serial_number,
            "status": it.status,
            "status_display": it.get_status_display(),
            "status_changed_at": changed.strftime("%d.%m.%Y") if changed else "",
            "executor_name": last_executor.get(it.id, ""),
            "last_operation": last_op.get(it.id, ""),
            "progress": f"{prog['completed']} / {prog['total']}",
            "progress_ratio": prog["ratio"],
            "url": reverse(url_name, args=[it.id]),
        })

    return {
        "type_title": tpl.short_name or tpl.designation,
        "year": year or "none",
        # total = реальное число карточек, а не сумма частей
        "stats": {**stats, "total": len(items)},
        "status_choices": [
            {"key": code, "label": label} for code, label in DEVICE_STATUS_CHOICES
        ],
        "cards": cards,
    }


def get_instance_preview(device_id=None, component_id=None) -> Dict[str, Any]:
    """Лёгкая карточка-превью одного экземпляра (без таблиц и связей)."""
    if device_id:
        obj = DeviceInstance.objects.select_related("template").filter(id=device_id).first()
        obj_type = "device"
    elif component_id:
        obj = ComponentInstance.objects.select_related("template").filter(id=component_id).first()
        obj_type = "component"
    else:
        raise ValidationError("Не передан id изделия")
    if not obj:
        raise NotFoundError("Изделие не найдено")

    tpl = obj.template
    changed = obj.status_changed_at or obj.updated_at or obj.created_at
    return {
        "id":                 obj.id,
        "panel_title":        _panel_title(obj, obj_type),
        "serial_number":      obj.serial_number,
        "status":             obj.status,
        "status_display":     obj.get_status_display(),
        "status_changed_at":  changed.strftime("%d.%m.%Y") if changed else "",
        "category_display":   tpl.get_category_display(),
        "subcategory_display": tpl.get_subcategory_display(),
        "designation":        tpl.designation,
        "created_at":         obj.created_at.strftime("%d.%m.%Y") if obj.created_at else "",
        "production_url":     reverse(f"production:open_{obj_type}", args=[obj.id]),
    }

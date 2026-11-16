import json
from datetime import datetime

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    PassportTemplate,
    PassportTemplateRow,
)
from staff.models import Employee

from .constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
)
from .form_schema import component_meta_fields, device_meta_fields


# ---------------------------------------------------------------------------
# Константы и маппинги
# ---------------------------------------------------------------------------

SECTION_TITLES = {
    "passport":            "Паспорт",
    "device_relations":    "Состав прибора",
    "component_relations": "Входимость",
}

MODELS_MAP = {
    "DeviceTemplate":    DeviceTemplate,
    "ComponentTemplate": ComponentTemplate,
    "PassportTemplate":  PassportTemplate,
}

SCHEMA_BUILDERS = {
    "device":    device_meta_fields,
    "component": component_meta_fields,
}


# ---------------------------------------------------------------------------
# Helpers: Схемы, источники и приведение типов
# ---------------------------------------------------------------------------

def _field_label(model, field_name):
    return str(model._meta.get_field(field_name).verbose_name)


def _build_table_schemas():
    """Декларативное описание колонок таблиц из verbose_name моделей."""
    widths = ["7%", "23%", "55%", "15%"]
    return {
        "passport": [
            {"key": "order",     "title": _field_label(PassportTemplateRow, "order"),      "width": widths[0], "type": "order"},
            {"key": "operation", "title": _field_label(PassportTemplateRow, "operation"),  "width": widths[1], "type": "textarea"},
            {"key": "content",   "title": _field_label(PassportTemplateRow, "content"),    "width": widths[2], "type": "textarea"},
            {"key": "norm",      "title": _field_label(PassportTemplateRow, "norm"),       "width": widths[3], "type": "text"},
        ],
        "device_relations": [
            {"key": "order",            "title": "№",                                         "width": widths[0], "type": "order"},
            {"key": "category_display", "title": _field_label(ComponentTemplate, "category"), "width": widths[1], "type": "readonly"},
            {"key": "id",               "title": "Наименование",                              "width": widths[2], "type": "select"},
        ],
        "component_relations": [
            {"key": "order",            "title": "№",                                      "width": widths[0], "type": "order"},
            {"key": "category_display", "title": _field_label(DeviceTemplate, "category"), "width": widths[1], "type": "readonly"},
            {"key": "id",               "title": "Наименование",                           "width": widths[2], "type": "select"},
        ],
    }
def _get_trees_data():
    devices_tree = {}
    component_tree = {}

    # 1. Собираем приборы и сортируем по отображаемому названию (алфавиту)
    devs = list(DeviceTemplate.objects.all())
    devs.sort(key=lambda d: (
        d.get_category_display() or "ЯЯЯ",
        d.get_subcategory_display() or "ЯЯЯ",
        (d.short_name or d.designation or "").lower(),
        (d.designation or "").lower(),
    ))

    for dev in devs:
        cat = dev.get_category_display() or "Без категории"
        subcat = dev.get_subcategory_display() or "Без подкатегории"
        title = f"{dev.short_name} [{dev.designation}]" if dev.short_name else dev.designation
        devices_tree.setdefault(cat, {}).setdefault(subcat, []).append({
            "id": dev.id,
            "title": title,
        })

    # 2. Собираем компоненты с такой же сортировкой
    comps = list(ComponentTemplate.objects.all())
    comps.sort(key=lambda c: (
        c.get_category_display() or "ЯЯЯ",
        c.get_subcategory_display() or "ЯЯЯ",
        (c.short_name or c.designation or "").lower(),
        (c.designation or "").lower(),
    ))

    for comp in comps:
        cat = comp.get_category_display() or "Без категории"
        subcat = comp.get_subcategory_display() or "Без подкатегории"
        title = f"{comp.short_name} [{comp.designation}]" if comp.short_name else comp.designation
        component_tree.setdefault(cat, {}).setdefault(subcat, []).append({
            "id": comp.id,
            "title": title,
        })

    return {
        "devices_tree": devices_tree,
        "component_tree": component_tree,
    }

def get_sources():
    """Единый реестр источников для полей типа enum и fk."""
    try:
        emp_tech = list(
            Employee.objects
            .filter(role='technologist')
            .values('id', 'full_name')
        )
        emp_all = list(
            Employee.objects
            .filter(role__in=['technologist', 'master'])
            .values('id', 'full_name')
        )
    except Exception:
        emp_tech, emp_all = [], []

    return {
        "DEVICE_CATEGORY_CHOICES": [
            {"value": v, "label": str(l)} for v, l in DEVICE_CATEGORY_CHOICES
        ],
        "DEVICE_SUBCATEGORY_CHOICES": [
            {"value": v, "label": str(l)} for v, l in DEVICE_SUBCATEGORY_CHOICES
        ],
        "DEVICE_SUBCATEGORIES_BY_CATEGORY": {
            cat: [{"value": v, "label": l} for v, l in subcats]
            for cat, subcats in DEVICE_SUBCATEGORIES_BY_CATEGORY.items()
        },
        "COMPONENT_CATEGORY_CHOICES": [
            {"value": v, "label": str(l)} for v, l in COMPONENT_CATEGORY_CHOICES
        ],
        "COMPONENT_SUBCATEGORY_CHOICES": [
            {"value": v, "label": str(l)} for v, l in COMPONENT_SUBCATEGORY_CHOICES
        ],
        "COMPONENT_SUBCATEGORIES_BY_CATEGORY": COMPONENT_SUBCATEGORIES_BY_CATEGORY,
        "employees_technologist": [
            {"value": e["id"], "label": e["full_name"]} for e in emp_tech
        ],
        "employees_all": [
            {"value": e["id"], "label": e["full_name"]} for e in emp_all
        ],
    }


def enrich_fields(fields_schema, sources):
    enriched = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        model = MODELS_MAP.get(field["target"])

        if "title" not in field and model:
            model_field_name = field["key"][:-3] if field["key"].endswith("_id") else field["key"]
            try:
                field["title"] = _field_label(model, model_field_name)
            except Exception:
                field["title"] = field["key"]

        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]

        # Оставляем только описание связи, без самих данных
        # (данные будут браться из payload.sources в JS)

        enriched.append(field)
    return enriched


def _extract_values(fields_schema, obj, tpl):
    """Собирает словарь текущих значений {key: value} из obj и tpl по схеме."""
    values = {}
    for field in fields_schema:
        key        = field["key"]
        source_obj = obj if field["target"] != "PassportTemplate" else tpl
        val        = getattr(source_obj, key, None) if source_obj else None

        if field["type"] == "date" and val:
            val = val.strftime("%Y-%m-%d")

        values[key] = val
    return values


def _cast_field_value(field, raw_val):
    """Приводит пришедшее с фронта значение к типу поля из схемы."""
    ftype = field["type"]

    if raw_val in ("", None):
        return None if ftype in ("integer", "date", "fk") else ""

    if ftype in ("integer", "fk"):
        return int(raw_val)
    if ftype == "date":
        return datetime.strptime(str(raw_val), "%Y-%m-%d").date()

    return str(raw_val).strip()


def _get_or_create_passport(obj):
    """Возвращает привязанный шаблон паспорта или создаёт базовый."""
    if obj.passport_template:
        return obj.passport_template

    tpl = PassportTemplate.objects.create(version=1)
    obj.passport_template = tpl
    obj.save(update_fields=["passport_template"])
    return tpl


def _build_panel_title(obj):
    return obj.short_name or obj.designation


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def passport_manager_home(request):
    """Главная страница редактора паспортов."""
    devices_tree   = {}
    component_tree = {}

    for dev in DeviceTemplate.objects.all().order_by('short_name', 'designation'):
        cat    = dev.get_category_display()    or "Без категории"
        subcat = dev.get_subcategory_display() or "Без подкатегории"
        devices_tree.setdefault(cat, {}).setdefault(subcat, []).append({
            "id":    dev.id,
            "title": f"{dev.short_name} [{dev.designation}]",
        })

    for comp in ComponentTemplate.objects.all().order_by('short_name', 'designation'):
        cat    = comp.get_category_display()    or "Без категории"
        subcat = comp.get_subcategory_display() or "Без подкатегории"
        component_tree.setdefault(cat, {}).setdefault(subcat, []).append({
            "id":    comp.id,
            "title": f"{comp.short_name} [{comp.designation}]",
        })

    trees = _get_trees_data()
    context = {
        "title": "Паспорта",
        "header": "Редактор шаблонов паспортов",
        "devices_tree": trees["devices_tree"],
        "component_tree": trees["component_tree"],
        "version": "2.0",
    }
    return render(request, "passport_manager/passport_manager_home.html", context)


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

def get_template_rows_api(request):
    """Возвращает схему полей, значения метаданных, строки паспорта и связи объекта."""
    device_id    = request.GET.get("device_template_id")
    component_id = request.GET.get("component_template_id")

    if device_id:
        obj_type = "device"
        obj      = get_object_or_404(DeviceTemplate, id=device_id)
    elif component_id:
        obj_type = "component"
        obj      = get_object_or_404(ComponentTemplate, id=component_id)
    else:
        return JsonResponse(
            {"success": False, "error": "Не указан ID объекта"}, status=400
        )

    tpl     = obj.passport_template
    sources = get_sources()
    fields  = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    values  = _extract_values(fields, obj, tpl)

    if obj_type == "device":
        relations_title = SECTION_TITLES["device_relations"]
        relations = [
            {
                "id": c.id,
                "category_display": c.get_category_display(),
                "subcategory_display": c.get_subcategory_display(),
                "short_name": c.short_name,
                "designation": c.designation,
            }
            for c in obj.components.all().order_by('category', 'subcategory', 'short_name')
        ]
        available_relations = [
            {
                "id": c.id,
                "category_display": c.get_category_display(),
                "subcategory_display": c.get_subcategory_display(),
                "short_name": c.short_name,
                "designation": c.designation,
            }
            for c in ComponentTemplate.objects.all().order_by('category', 'subcategory', 'short_name')
        ]
    else:
        relations_title = SECTION_TITLES["component_relations"]
        relations = [
            {
                "id": d.id,
                "category_display": d.get_category_display(),
                "subcategory_display": d.get_subcategory_display(),
                "short_name": d.short_name,
                "designation": d.designation,
            }
            for d in obj.device_templates.all().order_by('category', 'subcategory', 'short_name')
        ]
        available_relations = [
            {
                "id": d.id,
                "category_display": d.get_category_display(),
                "subcategory_display": d.get_subcategory_display(),
                "short_name": d.short_name,
                "designation": d.designation,
            }
            for d in DeviceTemplate.objects.all().order_by('category', 'subcategory', 'short_name')
        ]

    rows_data = []
    if tpl:
        rows_data = [
            {
                "id":        r.id,
                "order":     r.order,
                "operation": r.operation,
                "content":   r.content,
                "norm":      r.norm,
            }
            for r in tpl.rows.all()
        ]

    return JsonResponse({
        "success":                 True,
        "object_type":             obj_type,
        "object_id":               obj.id,
        "template_id":             tpl.id if tpl else None,
        "panel_title":             _build_panel_title(obj),
        "passport_section_title":  SECTION_TITLES["passport"],
        "relations_section_title": relations_title,
        "relations_schema_key":    "device_relations" if obj_type == "device" else "component_relations",
        "table_schemas":           _build_table_schemas(),
        "fields":                  fields,
        "values":                  values,
        "rows":                    rows_data,
        "relations":               relations,
        "available_relations":     available_relations,
        "sources":                 sources,
    })


@require_POST
def save_template_api(request):
    """Единое атомарное сохранение метаданных, строк паспорта и связей."""
    body         = json.loads(request.body)
    obj_type     = body.get("object_type")
    obj_id       = body.get("object_id")
    values       = body.get("values", {})
    rows         = body.get("rows", [])
    relation_ids = [int(x) for x in body.get("relation_ids", []) if str(x).isdigit()]

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        return JsonResponse(
            {"success": False, "error": "Некорректные параметры запроса"}, status=400
        )

    raw_fields     = SCHEMA_BUILDERS[obj_type]()
    ordered_fields = sorted(raw_fields, key=lambda f: bool(f.get("depends_on")))

    try:
        with transaction.atomic():
            model_cls = DeviceTemplate if obj_type == "device" else ComponentTemplate
            obj       = get_object_or_404(model_cls, id=obj_id)
            tpl       = _get_or_create_passport(obj)

            # 1. Поля метаданных по декларативной схеме
            for field in ordered_fields:
                key = field["key"]
                if key not in values:
                    continue

                casted = _cast_field_value(field, values[key])
                if field.get("required") and casted in ("", None):
                    return JsonResponse(
                        {"success": False, "error": f"Не заполнено обязательное поле: {key}"},
                        status=400,
                    )

                target_instance = tpl if field["target"] == "PassportTemplate" else obj
                setattr(target_instance, key, casted)

            obj.save()
            tpl.save()

            # 2. Строки таблицы паспорта
            tpl.rows.all().delete()
            PassportTemplateRow.objects.bulk_create([
                PassportTemplateRow(
                    template=tpl,
                    order=idx,
                    operation=(r.get("operation") or "").strip(),
                    content=(r.get("content")   or "").strip(),
                    norm=(r.get("norm")         or "Соотв").strip(),
                )
                for idx, r in enumerate(rows, start=1)
            ])

            # 3. Связи (Состав прибора или Входимость)
            if obj_type == "device":
                obj.components.set(relation_ids)
            else:
                obj.device_templates.set(relation_ids)

            return JsonResponse({
                "success": True,
                "template_id": tpl.id,
                "panel_title": _build_panel_title(obj),
                "trees": _get_trees_data(),
            })

    except IntegrityError:
        return JsonResponse(
            {
                "success": False,
                "error": "Нарушена уникальность (такой децимальный номер уже существует)",
            },
            status=400,
        )
    except ValueError as e:
        return JsonResponse(
            {"success": False, "error": f"Ошибка формата данных: {e}"}, status=400
        )


@require_POST
def delete_template_api(request):
    """Удаляет прибор или компонент вместе с привязанным шаблоном паспорта."""
    body     = json.loads(request.body)
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        return JsonResponse({"success": False, "error": "Не указан объект"}, status=400)

    with transaction.atomic():
        model_cls = DeviceTemplate if obj_type == "device" else ComponentTemplate
        obj       = get_object_or_404(model_cls, id=obj_id)

        if obj.passport_template:
            obj.passport_template.delete()
        obj.delete()

    return JsonResponse({
        "success": True,
        "trees": _get_trees_data(),
    })


@require_POST
def create_object_api(request):
    """Создаёт новый прибор/компонент вместе с пустым паспортом."""
    body = json.loads(request.body)
    obj_type = body.get("object_type")
    values = body.get("values", {})

    if obj_type not in SCHEMA_BUILDERS:
        return JsonResponse({"success": False, "error": "Неверный тип объекта"}, status=400)

    raw_fields = SCHEMA_BUILDERS[obj_type]()

    try:
        with transaction.atomic():
            model_cls = DeviceTemplate if obj_type == "device" else ComponentTemplate
            obj = model_cls()
            for field in raw_fields:
                if field["target"] != "PassportTemplate" and field["key"] in values:
                    casted = _cast_field_value(field, values[field["key"]])
                    setattr(obj, field["key"], casted)

            obj.save()

            # 2. Создаём пустой паспорт
            tpl = PassportTemplate.objects.create(version=1)
            obj.passport_template = tpl
            obj.save(update_fields=['passport_template'])

            # 3. Возвращаем ID
            return JsonResponse({
                "success": True,
                "object_id": obj.id,
                "object_type": obj_type,
                "trees": _get_trees_data(),
            })

    except IntegrityError:
        return JsonResponse(
            {"success": False, "error": "Такой децимальный номер уже существует"},
            status=400,
        )
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


def get_schema_api(request):
    """Возвращает пустую схему полей для создания нового объекта."""
    obj_type = request.GET.get("type")
    if obj_type not in SCHEMA_BUILDERS:
        return JsonResponse({"success": False, "error": "Неверный тип"}, status=400)

    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)

    # Все значения по умолчанию
    values = {}
    for f in fields:
        values[f["key"]] = ""

    return JsonResponse({
        "success": True,
        "fields": fields,
        "values": values,
        "sources": sources,
    })
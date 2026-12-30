"""Ленивая сборка дерева производства: Категория → Подкатегория → Изделие → Год (счетчик)."""

from typing import Any, Dict, List
from django.db.models import Count, Q
from django.db.models.functions import ExtractYear

from core_editor.tree import build_tree
from passport_manager.models import ComponentTemplate, DeviceTemplate
from production.models import ComponentInstance, DeviceInstance


def _build_lazy_tree(
    instance_model,
    template_model,
    obj_type: str,
    empty_message: str,
) -> Dict[str, Any]:
    """Строит дерево до уровня Год со счётчиками по статусам (без загрузки листьев)."""
    # 1. Группируем в БД по template_id, году создания и статусу
    groups = list(
        instance_model.objects
        .annotate(year=ExtractYear("created_at"))
        .values("template_id", "year", "status")
        .annotate(total=Count("id"))
    )

    # 2. Сводим статусы в счётчики по каждой паре (шаблон, год):
    #    {"total": N, "by_status": {"in_progress": 2, "completed": 1, ...}}
    stats: Dict[Any, Dict[str, Any]] = {}
    for g in groups:
        key = (g["template_id"], g["year"])
        entry = stats.setdefault(key, {"total": 0, "by_status": {}})
        entry["total"] += g["total"]
        status = g["status"] or ""
        entry["by_status"][status] = entry["by_status"].get(status, 0) + g["total"]

    # 3. Загружаем только нужные шаблоны для получения названий категорий и изделий
    tpl_ids = {k[0] for k in stats}
    templates = {
        t.id: t
        for t in template_model.objects.filter(id__in=tpl_ids)
    }

    # 4. Собираем вложенный словарь: cat -> subcat -> device_label -> list of year nodes
    grouped: Dict[str, Dict[str, Dict[str, List[Dict[str, Any]]]]] = {}

    for (tpl_id, year_val), entry in stats.items():
        tpl = templates.get(tpl_id)
        if not tpl:
            continue

        cat = tpl.get_category_display() or "Без категории"
        subcat = tpl.get_subcategory_display() or "Без подкатегории"
        desig_label = tpl.short_name if tpl.short_name else tpl.designation
        year_str = str(year_val) if year_val else "Год не указан"

        grouped.setdefault(cat, {}).setdefault(subcat, {}).setdefault(desig_label, []).append({
            "type": "lazy_branch",
            "title": year_str,
            "sort_year": year_val or 0,
            "total": entry["total"],
            "by_status": entry["by_status"],
            "lazy_params": {
                "obj_type": obj_type,
                "template_id": tpl.id,
                "year": year_val if year_val is not None else "none",
            },
        })

    if not grouped:
        return {"type": "branch", "children": [], "empty_message": empty_message}

    # 4. Превращаем в формат branch, совместимый с tree.js
    cat_nodes = []
    for cat in sorted(grouped.keys()):
        subcat_nodes = []
        for subcat in sorted(grouped[cat].keys()):
            dev_nodes = []
            for desig_label in sorted(grouped[cat][subcat].keys(), key=str.lower):
                years = grouped[cat][subcat][desig_label]
                # Сортируем годы: свежие сверху
                years.sort(key=lambda x: x["sort_year"], reverse=True)
                for y in years:
                    y.pop("sort_year", None)

                dev_nodes.append({
                    "type": "branch",
                    "title": desig_label,
                    "children": years,
                })
            subcat_nodes.append({
                "type": "branch",
                "title": subcat,
                "children": dev_nodes,
            })
        cat_nodes.append({
            "type": "branch",
            "title": cat,
            "children": subcat_nodes,
        })

    return {"type": "branch", "children": cat_nodes, "empty_message": empty_message}


def get_trees_data() -> Dict[str, Any]:
    """Возвращает оба дерева (без листьев) для первичной загрузки страницы."""
    return {
        "devices_tree": _build_lazy_tree(
            DeviceInstance, DeviceTemplate, "device", "Приборы не созданы"
        ),
        "component_tree": _build_lazy_tree(
            ComponentInstance, ComponentTemplate, "component", "Компоненты не созданы"
        ),
    }


def get_tree_leaves(obj_type: str, template_id: int, year: str) -> List[Dict[str, Any]]:
    """Подгружает список серийных номеров при клике на папку Год."""
    model = DeviceInstance if obj_type == "device" else ComponentInstance
    qs = model.objects.filter(template_id=template_id)

    if year == "none" or not year:
        qs = qs.filter(created_at__isnull=True)
    else:
        qs = qs.filter(created_at__year=int(year))

    items = list(qs.only("id", "serial_number", "status"))
    items.sort(key=lambda x: (x.serial_number or "").lower())

    return [
        {
            "id":           item.id,
            "title":        item.serial_number,
            "status":       item.status,
            "status_label": item.get_status_display(),
        }
        for item in items
    ]


def search_production_trees(query: str, limit: int = 100) -> Dict[str, Any]:
    """Ищет по серийному номеру, названию или децимальному номеру на сервере."""
    q = (query or "").strip()
    if not q:
        return get_trees_data()

    flt = (
        Q(serial_number__icontains=q)
        | Q(template__short_name__icontains=q)
        | Q(template__designation__icontains=q)
    )

    def _build_filtered(model, empty_msg):
        qs = list(
            model.objects.select_related("template")
            .filter(flt)
            .only(
                "id", "serial_number", "status", "created_at",
                "template__short_name", "template__designation",
                "template__category", "template__subcategory",
            )[:limit]
        )
        qs.sort(key=lambda obj: (
            obj.template.get_category_display() or "Без категории",
            obj.template.get_subcategory_display() or "Без подкатегории",
            (obj.template.designation or "").lower(),
            f"{9999 - (obj.created_at.year if obj.created_at else 0):04d}",
            (obj.serial_number or "").lower(),
        ))
        return build_tree(
            qs,
            key_fn=lambda obj: (
                obj.template.get_category_display() or "Без категории",
                obj.template.get_subcategory_display() or "Без подкатегории",
                obj.template.short_name or obj.template.designation,
                str(obj.created_at.year) if obj.created_at else "Год не указан",
            ),
            title_fn=lambda obj: obj.serial_number,
            empty_message=empty_msg,
            extra_fn=lambda obj: {
                "status":       obj.status,
                "status_label": obj.get_status_display(),
            },
        )

    return {
        "devices_tree": _build_filtered(DeviceInstance, "Ничего не найдено"),
        "component_tree": _build_filtered(ComponentInstance, "Ничего не найдено"),
    }# ---------------------------------------------------------------------------
# Дерево главной страницы (дашборд): Категория → Подкатегория → Год → Изделие.
# Лист — это shortname шаблона с id "template_id:год": клик по нему
# открывает карточки экземпляров (см. selectors.get_instance_cards).
# ---------------------------------------------------------------------------

def _build_dashboard_tree(
    instance_model,
    template_model,
    obj_type: str,
    empty_message: str,
    qs_filter=None,
) -> Dict[str, Any]:
    """Строит дерево до уровня «год — shortname» (без экземпляров)."""
    qs = instance_model.objects
    if qs_filter is not None:
        qs = qs.filter(qs_filter)

    groups = list(
        qs.annotate(year=ExtractYear("created_at"))
        .values("template_id", "year")
        .annotate(total=Count("id"))
    )

    tpl_ids = {g["template_id"] for g in groups}
    templates = {t.id: t for t in template_model.objects.filter(id__in=tpl_ids)}

    # cat -> subcat -> (year_sort, year_str) -> list of shortname-листьев
    grouped: Dict[str, Dict[str, Dict[str, List[Dict[str, Any]]]]] = {}
    for g in groups:
        tpl = templates.get(g["template_id"])
        if not tpl:
            continue
        cat = tpl.get_category_display() or "Без категории"
        subcat = tpl.get_subcategory_display() or "Без подкатегории"
        year_val = g["year"]
        year_str = str(year_val) if year_val else "Год не указан"
        short = tpl.short_name if tpl.short_name else tpl.designation

        grouped.setdefault(cat, {}).setdefault(subcat, {}).setdefault(
            (year_val or 0, year_str), []
        ).append({
            "type": "leaf",
            "id": f"{tpl.id}:{year_val if year_val is not None else 'none'}",
            "title": short,
        })

    if not grouped:
        return {"type": "branch", "children": [], "empty_message": empty_message}

    cat_nodes = []
    for cat in sorted(grouped.keys()):
        subcat_nodes = []
        for subcat in sorted(grouped[cat].keys()):
            year_nodes = []
            # Годы: свежие сверху
            for (_sort, year_str) in sorted(grouped[cat][subcat].keys(), reverse=True):
                leaves = grouped[cat][subcat][(_sort, year_str)]
                leaves.sort(key=lambda x: x["title"].lower())
                year_nodes.append({
                    "type": "branch",
                    "title": year_str,
                    "children": leaves,
                })
            subcat_nodes.append({
                "type": "branch",
                "title": subcat,
                "children": year_nodes,
            })
        cat_nodes.append({
            "type": "branch",
            "title": cat,
            "children": subcat_nodes,
        })

    return {"type": "branch", "children": cat_nodes, "empty_message": empty_message}


def get_dashboard_trees_data() -> Dict[str, Any]:
    """Оба дерева главной страницы для первичной загрузки."""
    return {
        "devices_tree": _build_dashboard_tree(
            DeviceInstance, DeviceTemplate, "device", "Приборы не созданы"
        ),
        "component_tree": _build_dashboard_tree(
            ComponentInstance, ComponentTemplate, "component", "Компоненты не созданы"
        ),
    }


def search_dashboard_trees(query: str) -> Dict[str, Any]:
    """Поиск по серийному номеру / названию / децимальному — то же дерево."""
    q = (query or "").strip()
    if not q:
        return get_dashboard_trees_data()

    flt = (
        Q(serial_number__icontains=q)
        | Q(template__short_name__icontains=q)
        | Q(template__designation__icontains=q)
    )
    return {
        "devices_tree": _build_dashboard_tree(
            DeviceInstance, DeviceTemplate, "device", "Ничего не найдено", flt
        ),
        "component_tree": _build_dashboard_tree(
            ComponentInstance, ComponentTemplate, "component", "Ничего не найдено", flt
        ),
    }

"""Построители схем и сериализаторы для таблиц связей.

Используются приложениями passport_manager и production.
Таблицы связей рендерятся на фронтенде через
``window.createRelationsTable.render()`` (main/static/main/js/create-relations-table.js).
"""

from typing import Any, Dict, List


def composition_relation_schema(
    title: str,
    empty_text: str,
    cat_options: List[Dict[str, Any]],
    subcat_options: List[Dict[str, Any]],
    extra_columns: List[Dict[str, Any]] = None,
    **ui: Any,
) -> Dict[str, Any]:
    """Схема таблицы связей «Состав»/«Входимость» для createRelationsTable.

    Строка связи смешанная: поле ``id`` хранит составное значение
    ``"<kind>:<id>"`` (kind — 'component' | 'device'), рендерится как
    ссылка в режиме просмотра и как каскадный селект в режиме правки.

    Дополнительные ui-параметры (readonly=True, allowDuplicates=True, ...)
    прокидываются в schema.ui как есть.
    """
    columns = [
        {"key": "category",    "title": "Категория",    "type": "select", "options": cat_options,    "width": "20%"},
        {"key": "subcategory", "title": "Подкатегория", "type": "select", "options": subcat_options, "width": "20%"},
        {"key": "id",          "title": "Наименование", "type": "item"},
        *(extra_columns or []),
    ]
    return {
        "title": title,
        "columns": columns,
        "ui": {"emptyText": empty_text, **ui},
    }


def serialize_composition_item(kind: str, obj: Any, qty: int = None) -> Dict[str, Any]:
    """Строка смешанного состава: kind — 'component' | 'device'.

    obj — шаблон или экземпляр с атрибутами id, category, subcategory,
    short_name, designation и методами get_category_display() /
    get_subcategory_display().
    """
    label = f"{obj.short_name} [{obj.designation}]" if obj.short_name else obj.designation
    item = {
        "kind":                kind,
        "id":                  obj.id,
        "category":            obj.category or "",
        "subcategory":         obj.subcategory or "",
        "category_display":    obj.get_category_display() or "",
        "subcategory_display": obj.get_subcategory_display() or "",
        "label":               label,
    }
    if qty is not None:
        item["qty"] = qty
    return item


def attach_parent_category(
    subcat_choices: Any,
    by_category_map: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Добавляет ключ 'category' в опции подкатегорий на основе словаря {категория: [подкатегории]}."""
    parent_by_sub: Dict[str, str] = {}
    for cat_code, sub_items in (by_category_map or {}).items():
        for item in sub_items:
            if isinstance(item, (list, tuple)) and item:
                sub_code = item[0]
            elif isinstance(item, dict):
                sub_code = item.get("value", "")
            else:
                sub_code = item
            parent_by_sub[str(sub_code)] = str(cat_code)

    result: List[Dict[str, str]] = []
    for val, label in subcat_choices:
        result.append({
            "value": str(val),
            "label": str(label),
            "category": parent_by_sub.get(str(val), ""),
        })
    return result

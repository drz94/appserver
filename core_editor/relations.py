from typing import Any, Callable, Dict, List, Optional


def build_cascade_relation_schema(
    title: str,
    empty_text: str,
    cat_options: List[Dict[str, Any]],
    subcat_options: List[Dict[str, Any]],
    *,
    readonly: bool = False,
    item_title: str = "Наименование",
    widths: Optional[List[int]] = None,
    extra_columns: Optional[List[Dict[str, Any]]] = None,
    allow_duplicates: bool = False,
) -> Dict[str, Any]:
    """Возвращает готовую схему каскадной таблицы связей + опциональные доп. столбцы."""
    w = widths or ([6, 15, 15, 32,32] if extra_columns else [6, 15,15, 32+32])#пока 1

    ui: Dict[str, Any] = {
        "emptyText":        empty_text,
        "mergeByKey":       "category",
        "mergeColumns":     ["category", "subcategory"],
        "cascadeRelations": True,
        "allowDuplicates":  allow_duplicates,
    }
    if readonly:
        ui["readonly"] = True

    columns: List[Dict[str, Any]] = [
        {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
        {
            "key":     "category",
            "title":   "Категория",
            "width":   f"{w[1]}%",
            "type":    "select",
            "options": cat_options,
        },
        {
            "key":               "subcategory",
            "title":             "Подкатегория",
            "width":             f"{w[2]}%",
            "type":              "select",
            "options":           subcat_options,
            "filterByKeys":      ["category"],
            "requireParentKeys": ["category"],
        },
        {
            "key":               "id",
            "title":             item_title,
            "width":             f"{w[3]}%",
            "type":              "select",
            "filterByKeys":      ["category", "subcategory"],
            "requireParentKeys": ["category", "subcategory"],
        },
    ]

    if extra_columns:
        columns.extend(extra_columns)

    return {
        "title":   title,
        "ui":      ui,
        "columns": columns,
    }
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


def extract_valid_relation_ids(
    raw_relations: Any,
    fallback_ids: Any = None,
) -> List[int]:
    """Отбрасывает строки связей, где пустой хотя бы один столбец (category, subcategory, id)."""
    if isinstance(raw_relations, list):
        valid_ids: List[int] = []
        for row in raw_relations:
            if not isinstance(row, dict):
                continue
            cat = str(row.get("category") or "").strip()
            sub = str(row.get("subcategory") or "").strip()
            obj_id = str(row.get("id") or "").strip()

            if not (cat and sub and obj_id and obj_id.isdigit()):
                continue
            valid_ids.append(int(obj_id))
        return valid_ids

    if isinstance(fallback_ids, list):
        return [int(x) for x in fallback_ids if str(x).isdigit()]
    return []

def serialize_relation_items(
    queryset: Any,
    *,
    template_getter: Optional[Callable[[Any], Any]] = None,
    short_name_fn: Optional[Callable[[Any, Any], str]] = None,
) -> List[Dict[str, Any]]:
    """Превращает queryset шаблонов или экземпляров в список словарей для каскада."""
    result: List[Dict[str, Any]] = []

    for item in queryset:
        tpl = template_getter(item) if template_getter else item
        short = (
            short_name_fn(item, tpl)
            if short_name_fn
            else (tpl.short_name or tpl.designation)
        )

        result.append({
            "id":                  item.id,
            "category":            tpl.category or "",
            "category_display":    tpl.get_category_display(),
            "subcategory":         tpl.subcategory or "",
            "subcategory_display": tpl.get_subcategory_display(),
            "short_name":          short,
            "designation":         tpl.designation,
        })

    return result
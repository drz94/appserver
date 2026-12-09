"""Чтение таблиц экземпляра: сборка из владельцев, отметки, сортировка."""
import re
from typing import Any, Dict, List
from production.services.helpers import natural_sort_key
from core_editor.tables import extract_tables

def extract_instance_tables(obj: Any, passport: Any,
                            tables_spec: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Собирает таблицы из разных владельцев (паспорт, прибор, шаблон паспорта)."""
    tpl_passport = getattr(obj.template, "passport_template", None)
    owners_map = {
        "passport":          passport,
        "instance":          obj,
        "template_passport": tpl_passport,
    }
    result: Dict[str, List[Dict[str, Any]]] = {}
    for spec in tables_spec:
        owner_obj = owners_map.get(spec.get("owner", "passport"))
        rows = extract_tables(owner_obj, [spec])[spec["key"]]
        if owner_obj is not None and spec.get("ui", {}).get("completion"):
            _attach_completion(owner_obj, spec, rows)
        # sortByChoices: алфавит отображаемых значений (объединение ячеек
        # на фронте работает по соседним строкам → сортировка на чтении).
        sort_field = spec.get("ui", {}).get("sortByChoices")
        if sort_field and rows:
            labels = dict(spec["model"]._meta.get_field(sort_field).choices or [])
            rows.sort(key=lambda r: (
                str(labels.get(r.get(sort_field), "")).lower(), r.get("id") or 0))
        elif spec["key"] == "passport" and rows:
            rows.sort(key=lambda r: (natural_sort_key(r.get("order")), r.get("id") or 0))
        result[spec["key"]] = rows
    return result
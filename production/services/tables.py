"""Чтение таблиц экземпляра: сборка из владельцев, отметки, сортировка."""
from typing import Any, Dict, List

from core_editor.tables import extract_tables
from production.services.completion import attach_completion
from production.services.factory import stamp_passport_tables
from core_editor.utils import order_key


def extract_instance_tables(obj, passport, tables_spec) -> Dict[str, List[Dict[str, Any]]]:
    tpl_passport = getattr(obj.template, "passport_template", None)
    owners_map = {"passport": passport, "instance": obj, "template_passport": tpl_passport}
    result: Dict[str, List[Dict[str, Any]]] = {}
    for spec in tables_spec:
        owner_obj = owners_map.get(spec.get("owner", "passport"))
        rows = extract_tables(owner_obj, [spec])[spec["key"]]
        if owner_obj is not None and spec.get("ui", {}).get("completion"):
            attach_completion(owner_obj, spec, rows)
        sort_field = spec.get("ui", {}).get("sortByChoices")
        if sort_field and rows:
            labels = dict(spec["model"]._meta.get_field(sort_field).choices or [])
            rows.sort(key=lambda r: (str(labels.get(r.get(sort_field), "")).lower(),
                                     r.get("id") or 0))
        elif spec["key"] == "passport" and rows:
            rows.sort(key=lambda r: (order_key(r.get("order")), r.get("id") or 0))
        result[spec["key"]] = rows
    # Последним шагом: btk_required — не колонка схемы, extract_tables его
    # не отдаёт, а без него фронт считает БТК обязательным у каждой строки
    return stamp_passport_tables(result, passport, tables_spec)
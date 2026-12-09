"""Заголовок панели редактора шаблонов (presentation)."""
from typing import Any


def panel_title(obj: Any, obj_type: str) -> str:
    subcategory = obj.get_subcategory_display() or ""
    designation = obj.designation or ""
    denotation = getattr(obj, "denotation", "") or ""
    base = (f"{obj.display_name} [{designation}]"
            if obj.short_name and designation else obj.display_name)
    parts = [subcategory]
    if denotation and denotation != designation:
        parts.append(denotation)
    parts.append(base)
    return " ".join(p for p in parts if p)
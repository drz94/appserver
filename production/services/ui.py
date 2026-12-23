"""Заголовки панелей и паспортов, собираемые из объекта (presentation)."""
from typing import Any


def panel_title(obj: Any, obj_type: str) -> str:
    """Заголовок правой панели — по подкатегории (ОИУС / Катушка / ...)."""
    tpl = obj.template
    subcategory = tpl.get_subcategory_display() or tpl.subcategory
    if not subcategory:
        subcategory = "Прибор" if obj_type == "device" else "Компонент"
    return (f"{subcategory} {tpl.display_name} "
            f"№{obj.serial_number} [{obj.get_status_display()}]")


def passport_title(obj: Any, obj_type: str) -> str:
    """Заголовок Passport.title — без слов 'Прибор'/'Компонент'."""
    tpl = obj.template
    if obj_type == "device":
        parts = ["Паспорт"]
        if tpl.denotation:
            parts.append(tpl.denotation)
        parts.append(tpl.display_name)
        parts.append(f"№{obj.serial_number}")
        return " ".join(parts)
    # Компонент: «Паспорт БЦО [ПНСК.…] №123», иначе только имя
    if tpl.short_name and tpl.designation:
        return f"Паспорт {tpl.short_name} [{tpl.designation}] №{obj.serial_number}"
    return f"Паспорт {tpl.display_name} №{obj.serial_number}"
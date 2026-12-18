"""Заголовки панелей конфигураций, собираемые из объекта (presentation)."""
from typing import Any


def panel_title(cfg: Any) -> str:
    """Имя сущности для правой панели: «АБВГ.123456.001 [Угол]».

    Префиксы «Конфигурация » / «Редактирование: » добавляет JS.
    """
    designation = cfg.device_template.designation or "Без обозначения"
    name = cfg.name or "Основная"
    return f"{designation} [{name}]"
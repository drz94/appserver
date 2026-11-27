"""Сборка дерева производства: Категория → Подкатегория → Децимальный № → Год → Заводской №."""

from typing import Any, Dict, Tuple

from core_editor.tree import build_tree
from production.models import ComponentInstance, DeviceInstance


def _device_title(obj: DeviceInstance) -> str:
    """Подпись листа для прибора."""
    name = obj.template.short_name or obj.template.designation
    return f"№{obj.serial_number}"


def _component_title(obj: ComponentInstance) -> str:
    name = obj.template.short_name or obj.template.designation
    return f"№{obj.serial_number}"


def _device_sort_key(obj: DeviceInstance) -> Tuple[str, str, str, str, str]:
    """
    Сортировка до build_tree:
    категория → подкатегория → децимальный № → год (новые сверху) → серийный.
    """
    tpl = obj.template
    cat    = tpl.get_category_display()    or "Без категории"
    subcat = tpl.get_subcategory_display() or "Без подкатегории"
    desig  = (tpl.designation or "").lower()
    # Год: новые сверху -> инвертируем через строку (9999 - год)
    year   = obj.created_at.year if obj.created_at else 0
    year_key = f"{9999 - year:04d}"
    serial = (obj.serial_number or "").lower()
    return (cat, subcat, desig, year_key, serial)


def _device_key(obj: DeviceInstance) -> Tuple[str, str, str, str]:
    """
    Кортеж уровней для build_tree (все, кроме последнего, станут ветками):
      Категория → Подкатегория → «децимальный + краткое имя» → Год
    Последний уровень — лист с заводским номером.
    """
    tpl = obj.template
    cat    = tpl.get_category_display()    or "Без категории"
    subcat = tpl.get_subcategory_display() or "Без подкатегории"
    desig_label = (
        f"{tpl.short_name}"
        if tpl.short_name
        else tpl.designation
    )
    year_label = str(obj.created_at.year) if obj.created_at else "Год не указан"
    return (cat, subcat, desig_label, year_label)


def _component_sort_key(obj: ComponentInstance) -> Tuple[str, str, str, str, str]:
    tpl = obj.template
    cat    = tpl.get_category_display()    or "Без категории"
    subcat = tpl.get_subcategory_display() or "Без подкатегории"
    desig  = (tpl.designation or "").lower()
    year   = obj.created_at.year if obj.created_at else 0
    year_key = f"{9999 - year:04d}"
    serial = (obj.serial_number or "").lower()
    return (cat, subcat, desig, year_key, serial)


def _component_key(obj: ComponentInstance) -> Tuple[str, str, str, str]:
    tpl = obj.template
    cat    = tpl.get_category_display()    or "Без категории"
    subcat = tpl.get_subcategory_display() or "Без подкатегории"
    desig_label = (
        f"{tpl.short_name}"
        if tpl.short_name
        else tpl.designation
    )
    year_label = str(obj.created_at.year) if obj.created_at else "Год не указан"
    return (cat, subcat, desig_label, year_label)


def get_trees_data() -> Dict[str, Any]:
    """Возвращает оба дерева в формате branch/leaf."""
    devices = list(
        DeviceInstance.objects.select_related("template")
    )
    devices.sort(key=_device_sort_key)

    components = list(
        ComponentInstance.objects.select_related("template")
    )
    components.sort(key=_component_sort_key)

    devices_tree = build_tree(
        devices,
        key_fn=_device_key,
        title_fn=_device_title,
        empty_message="Приборы не созданы",
    )
    component_tree = build_tree(
        components,
        key_fn=_component_key,
        title_fn=_component_title,
        empty_message="Компоненты не созданы",
    )

    return {
        "devices_tree":   devices_tree,
        "component_tree": component_tree,
    }
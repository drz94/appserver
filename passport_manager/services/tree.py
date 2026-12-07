"""Сборка деревьев приборов и компонентов через core_editor.tree."""

from typing import Any, Dict, Tuple

from core_editor.tree import build_tree
from passport_manager.models import ComponentTemplate, DeviceTemplate


def _item_title(obj: Any) -> str:
    if obj.short_name:
        return f"{obj.short_name} [{obj.designation}]"
    return obj.designation


def _sort_key(obj: Any) -> Tuple[str, str, str, str]:
    cat = obj.get_category_display() or "Без категории"
    subcat = obj.get_subcategory_display() or "Без подкатегории"
    name = (obj.short_name or obj.designation or "").lower()
    designation = (obj.designation or "").lower()
    return (cat, subcat, name, designation)


def _tree_key(obj: Any) -> Tuple[str, str]:
    cat = obj.get_category_display() or "Без категории"
    subcat = obj.get_subcategory_display() or "Без подкатегории"
    return (cat, subcat)


def get_trees_data() -> Dict[str, Any]:
    """Возвращает оба дерева в формате branch/leaf."""
    devs = list(DeviceTemplate.objects.all())
    devs.sort(key=_sort_key)

    comps = list(ComponentTemplate.objects.all())
    comps.sort(key=_sort_key)

    devices_tree = build_tree(
        devs,
        key_fn=_tree_key,
        title_fn=_item_title,
        empty_message="Приборы не созданы",
    )
    component_tree = build_tree(
        comps,
        key_fn=_tree_key,
        title_fn=_item_title,
        empty_message="Компоненты не созданы",
    )

    return {
        "devices_tree": devices_tree,
        "component_tree": component_tree,
    }
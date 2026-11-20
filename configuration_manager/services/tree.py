"""Сборка дерева конфигураций: Категория → Прибор → Конфигурация."""

from typing import Any, Dict, Tuple

from core_editor.tree import build_tree
from configuration_manager.models import DeviceCalculationConfig


def _dev_label(dev: Any) -> str:
    if dev.short_name:
        return f"{dev.short_name} [{dev.designation}]"
    if dev.designation:
        return dev.designation
    return "Без обозначения"


def _sort_key(cfg: Any) -> Tuple[str, str, str]:
    category = cfg.device_template.get_category_display()
    if not category:
        category = "Без категории"

    designation = cfg.device_template.designation or ""
    name = cfg.name or ""

    return (category, designation.lower(), name.lower())


def _tree_key(cfg: Any) -> Tuple[Any, str]:
    category = cfg.device_template.get_category_display()
    device = _dev_label(cfg.device_template)
    return (category, device)


def _tree_title(cfg: Any) -> str:
    return cfg.name


def configs_tree() -> Dict[str, Any]:
    """Возвращает корневой узел branch/leaf для фронта."""
    qs = DeviceCalculationConfig.objects.select_related("device_template")
    items = sorted(qs, key=_sort_key)

    return build_tree(
        items,
        key_fn=_tree_key,
        title_fn=_tree_title,
        empty_message="Конфигурации не найдены",
    )
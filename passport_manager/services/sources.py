"""Справочники для passport_manager с кэшированием через core_editor."""

from typing import Any, Dict, List

from core_editor.sources import build_sources, clear_cache
from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
)
from staff.models import Employee


def _choices_to_list(choices: Any) -> List[Dict[str, str]]:
    result: List[Dict[str, str]] = []
    for val, label in choices:
        result.append({"value": val, "label": str(label)})
    return result


def _device_category_choices() -> List[Dict[str, str]]:
    return _choices_to_list(DEVICE_CATEGORY_CHOICES)


def _device_subcategory_choices() -> List[Dict[str, str]]:
    return _choices_to_list(DEVICE_SUBCATEGORY_CHOICES)


def _component_category_choices() -> List[Dict[str, str]]:
    return _choices_to_list(COMPONENT_CATEGORY_CHOICES)


def _component_subcategory_choices() -> List[Dict[str, str]]:
    return _choices_to_list(COMPONENT_SUBCATEGORY_CHOICES)


def _employees_technologist() -> List[Dict[str, Any]]:
    try:
        qs = Employee.objects.filter(role="technologist").values("id", "full_name")
        result: List[Dict[str, Any]] = []
        for emp in qs:
            result.append({"value": emp["id"], "label": emp["full_name"]})
        return result
    except Exception:
        return []


def _employees_all() -> List[Dict[str, Any]]:
    try:
        qs = Employee.objects.filter(role__in=["technologist", "master"]).values("id", "full_name")
        result: List[Dict[str, Any]] = []
        for emp in qs:
            result.append({"value": emp["id"], "label": emp["full_name"]})
        return result
    except Exception:
        return []


REGISTRY = {
    "DEVICE_CATEGORY_CHOICES": _device_category_choices,
    "DEVICE_SUBCATEGORY_CHOICES": _device_subcategory_choices,
    "COMPONENT_CATEGORY_CHOICES": _component_category_choices,
    "COMPONENT_SUBCATEGORY_CHOICES": _component_subcategory_choices,
    "employees_technologist": _employees_technologist,
    "employees_all": _employees_all,
}


def get_sources() -> Dict[str, Any]:
    """Возвращает плоские списки из кэша + вложенные маппинги подкатегорий."""
    data: Dict[str, Any] = build_sources(REGISTRY)

    dev_sub_map: Dict[str, List[Dict[str, str]]] = {}
    for cat, subcats in DEVICE_SUBCATEGORIES_BY_CATEGORY.items():
        dev_sub_map[cat] = _choices_to_list(subcats)

    data["DEVICE_SUBCATEGORIES_BY_CATEGORY"] = dev_sub_map
    data["COMPONENT_SUBCATEGORIES_BY_CATEGORY"] = COMPONENT_SUBCATEGORIES_BY_CATEGORY
    return data


def invalidate_sources_cache() -> None:
    clear_cache()
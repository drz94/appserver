"""Справочники для passport_manager с кэшированием через core_editor."""

from typing import Any, Callable, Dict, List
from core_editor.relations import attach_parent_category
from core_editor.sources import build_sources, clear_cache
from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
    DOC_TYPE_CHOICES,
)
from passport_manager.models import ComponentTemplate, DeviceTemplate, PassportTemplate


def _choices_to_list(choices: Any) -> List[Dict[str, str]]:
    result: List[Dict[str, str]] = []
    for val, label in choices:
        result.append({"value": val, "label": str(label)})
    return result


def _employees_for_field(field_name: str) -> List[Dict[str, Any]]:
    """Читает limit_choices_to и целевую модель из поля PassportTemplate."""
    try:
        field = PassportTemplate._meta.get_field(field_name)
        target_model = field.remote_field.model
        limit = field.get_limit_choices_to() or {}

        qs = target_model.objects.filter(**limit).values("id", "full_name")
        result: List[Dict[str, Any]] = []
        for emp in qs:
            result.append({"value": emp["id"], "label": emp["full_name"]})
        return result
    except Exception:
        return []


def _employees_technologist() -> List[Dict[str, Any]]:
    return _employees_for_field("created_by")


def _employees_all() -> List[Dict[str, Any]]:
    return _employees_for_field("updated_by")


_CHOICE_CONSTANTS = {
    "DEVICE_CATEGORY_CHOICES":    DEVICE_CATEGORY_CHOICES,
    "COMPONENT_CATEGORY_CHOICES": COMPONENT_CATEGORY_CHOICES,
    "DOC_TYPE_CHOICES":           DOC_TYPE_CHOICES,
}

def _existing_objects(model_cls: Any) -> List[Dict[str, Any]]:
    result = []
    qs = model_cls.objects.all().order_by("category", "subcategory", "short_name", "designation")
    for obj in qs:
        label = f"{obj.short_name} [{obj.designation}]" if obj.short_name else obj.designation
        result.append({
            "value": obj.id,
            "label": label,
            "group": obj.get_category_display() or "Без категории",
        })
    return result


def _merged_subcategory_options() -> List[Dict[str, Any]]:
    """Подкатегории приборов + компонентов с привязкой к родительской категории."""
    return attach_parent_category(
        DEVICE_SUBCATEGORY_CHOICES + COMPONENT_SUBCATEGORY_CHOICES,
        {**DEVICE_SUBCATEGORIES_BY_CATEGORY, **COMPONENT_SUBCATEGORIES_BY_CATEGORY},
    )


REGISTRY: Dict[str, Callable[[], List[Any]]] = {
    "employees_technologist": _employees_technologist,
    "employees_all": _employees_all,
    "existing_devices": lambda: _existing_objects(DeviceTemplate),
    "existing_components": lambda: _existing_objects(ComponentTemplate),
    "DEVICE_SUBCATEGORY_CHOICES": lambda: attach_parent_category(
        DEVICE_SUBCATEGORY_CHOICES, DEVICE_SUBCATEGORIES_BY_CATEGORY
    ),
    "COMPONENT_SUBCATEGORY_CHOICES": lambda: attach_parent_category(
        COMPONENT_SUBCATEGORY_CHOICES, COMPONENT_SUBCATEGORIES_BY_CATEGORY
    ),
    # Смешанный состав прибора: категории/подкатегории и приборов, и компонентов
    "COMPOSITION_CATEGORY_CHOICES": lambda: _choices_to_list(
        DEVICE_CATEGORY_CHOICES + COMPONENT_CATEGORY_CHOICES
    ),
    "COMPOSITION_SUBCATEGORY_CHOICES": _merged_subcategory_options,
}

for _name, _choices in _CHOICE_CONSTANTS.items():
    REGISTRY[_name] = lambda c=_choices: _choices_to_list(c)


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
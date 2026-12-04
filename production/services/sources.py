"""Справочники для production с кэшированием через core_editor."""

from typing import Any, Callable, Dict, List, Optional
from core_editor.relations import attach_parent_category
from core_editor.sources import build_sources, clear_cache
from production.constants import DEVICE_STATUS_CHOICES
from production.models import ComponentInstance, DeviceInstance
from passport_manager.models import ComponentTemplate, DeviceTemplate

from staff.models import Employee
from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORIES_BY_CATEGORY,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORIES_BY_CATEGORY,
    DEVICE_SUBCATEGORY_CHOICES,
    DOC_TYPE_CHOICES,
)

_CHOICE_CONSTANTS = {
    "DEVICE_STATUS_CHOICES": DEVICE_STATUS_CHOICES,
    "DOC_TYPE_CHOICES": DOC_TYPE_CHOICES,
    "DEVICE_CATEGORY_CHOICES": DEVICE_CATEGORY_CHOICES,
    "COMPONENT_CATEGORY_CHOICES": COMPONENT_CATEGORY_CHOICES,
}

def _choices_to_list(choices: Any) -> List[Dict[str, str]]:
    result: List[Dict[str, str]] = []
    for val, label in choices:
        result.append({"value": val, "label": str(label)})
    return result


def _employees_qs(role: Optional[str] = None):
    """QuerySet сотрудников (для сериализации и проверки при сохранении)."""
    qs = Employee.objects.all().order_by("full_name")
    if role:
        qs = qs.filter(role=role)
    return qs

def _employees_for_role(role_code: str) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for emp in _employees_qs(role_code).values("id", "full_name"):
        result.append({"value": emp["id"], "label": emp["full_name"]})
    return result


def _btk_employees() -> List[Dict[str, Any]]:
    return _employees_for_role("btk")


def _employees_all() -> List[Dict[str, Any]]:
    """Все сотрудники без фильтра по роли (исполнитель — любой человек)."""
    result: List[Dict[str, Any]] = []
    for emp in _employees_qs().values("id", "full_name"):
        result.append({"value": emp["id"], "label": emp["full_name"]})
    return result


def _responsible_role_choices() -> List[Dict[str, Any]]:
    """Роли ответственных — тот же список, что в паспорт-менеджере."""
    from passport_manager.table_schema import _role_options
    return _role_options()

def _active_categories(
    qs: Any,
    all_choices: Any,
    field_name: str = "category",
) -> List[Dict[str, str]]:
    """Оставляет только категории, присутствующие в переданном QuerySet."""
    active_codes = set(qs.values_list(field_name, flat=True).distinct())
    return [
        {"value": val, "label": str(label)}
        for val, label in all_choices
        if val in active_codes
    ]


def _active_subcategories(
    qs: Any,
    all_subcat_choices: Any,
    by_category_map: Dict[str, Any],
    field_name: str = "subcategory",
) -> List[Dict[str, str]]:
    """Оставляет только подкатегории, присутствующие в переданном QuerySet."""
    active_codes = set(qs.values_list(field_name, flat=True).distinct())
    flat = attach_parent_category(all_subcat_choices, by_category_map)
    return [item for item in flat if item["value"] in active_codes]

# ---------------------------------------------------------------------------
# Шаблоны (для модалки создания экземпляра)
# ---------------------------------------------------------------------------

def _existing_objects(model_cls: Any) -> List[Dict[str, Any]]:
    """Список типов (шаблонов) для select в модалке создания."""
    result = []
    qs = (
        model_cls.objects.filter(passport_template__isnull=False)
        .order_by("category", "subcategory", "short_name", "designation")
    )
    for obj in qs:
        label = (
            f"{obj.short_name} [{obj.designation}]"
            if obj.short_name
            else obj.designation
        )
        result.append({
            "value":       obj.id,
            "label":       label,
            "group":       obj.get_category_display() or "Без категории",
            "category":    obj.category or "",
            "subcategory": obj.subcategory or "",
        })
    return result


def _device_templates() -> List[Dict[str, Any]]:
    return _existing_objects(DeviceTemplate)


def _component_templates() -> List[Dict[str, Any]]:
    return _existing_objects(ComponentTemplate)

_tpl_dev_qs  = DeviceTemplate.objects.filter(passport_template__isnull=False)
_tpl_comp_qs = ComponentTemplate.objects.filter(passport_template__isnull=False)
_inst_dev_qs  = DeviceInstance.objects.all()
_inst_comp_qs = ComponentInstance.objects.all()

REGISTRY: Dict[str, Callable[[], List[Any]]] = {
    "btk_employees": _btk_employees,
    "employees_all": _employees_all,
    "RESPONSIBLE_ROLE_CHOICES": _responsible_role_choices,
    "device_templates": _device_templates,
    "component_templates": _component_templates,

    # 1. Для модалки создания (по шаблонам с паспортом)
    "DEVICE_CATEGORY_CHOICES": lambda: _active_categories(
        _tpl_dev_qs, DEVICE_CATEGORY_CHOICES
    ),
    "COMPONENT_CATEGORY_CHOICES": lambda: _active_categories(
        _tpl_comp_qs, COMPONENT_CATEGORY_CHOICES
    ),
    "DEVICE_SUBCATEGORY_CHOICES": lambda: _active_subcategories(
        _tpl_dev_qs, DEVICE_SUBCATEGORY_CHOICES, DEVICE_SUBCATEGORIES_BY_CATEGORY
    ),
    "COMPONENT_SUBCATEGORY_CHOICES": lambda: _active_subcategories(
        _tpl_comp_qs, COMPONENT_SUBCATEGORY_CHOICES, COMPONENT_SUBCATEGORIES_BY_CATEGORY
    ),

    # 2. Для таблиц связей (по реально выпущенным экземплярам)
    "INSTANCE_DEVICE_CATEGORY_CHOICES": lambda: _active_categories(
        _inst_dev_qs, DEVICE_CATEGORY_CHOICES, "template__category"
    ),
    "INSTANCE_COMPONENT_CATEGORY_CHOICES": lambda: _active_categories(
        _inst_comp_qs, COMPONENT_CATEGORY_CHOICES, "template__category"
    ),
    "INSTANCE_DEVICE_SUBCATEGORY_CHOICES": lambda: _active_subcategories(
        _inst_dev_qs, DEVICE_SUBCATEGORY_CHOICES, DEVICE_SUBCATEGORIES_BY_CATEGORY, "template__subcategory"
    ),
    "INSTANCE_COMPONENT_SUBCATEGORY_CHOICES": lambda: _active_subcategories(
        _inst_comp_qs, COMPONENT_SUBCATEGORY_CHOICES, COMPONENT_SUBCATEGORIES_BY_CATEGORY, "template__subcategory"
    ),
}

# Все роли из Employee — по одной на каждую (role_assembler_pcb, role_tester, ...)
for _role_code, _role_label in Employee.ROLE_CHOICES:
    REGISTRY[f"role_{_role_code}"] = lambda r=_role_code: _employees_for_role(r)

# Плоские константы (enum)
for _name, _choices in _CHOICE_CONSTANTS.items():
    REGISTRY[_name] = lambda c=_choices: _choices_to_list(c)


# ---------------------------------------------------------------------------
# Публичный API
# ---------------------------------------------------------------------------

def get_sources() -> Dict[str, Any]:
    """Возвращает все справочники из кэша.

    Ключи:
      - btk_employees
      - device_templates / component_templates
      - role_<code> для каждой роли Employee
      - DEVICE_STATUS_CHOICES
    """
    return build_sources(REGISTRY)


def invalidate_sources_cache() -> None:
    clear_cache()
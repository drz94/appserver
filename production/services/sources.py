"""Справочники для production с кэшированием через core_editor."""

from typing import Any, Callable, Dict, List, Optional

from core_editor.sources import build_sources, clear_cache
from production.constants import DEVICE_STATUS_CHOICES
from passport_manager.models import ComponentTemplate, DeviceTemplate
from staff.models import Employee
from passport_manager.constants import DOC_TYPE_CHOICES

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


# ---------------------------------------------------------------------------
# Шаблоны (для модалки создания экземпляра)
# ---------------------------------------------------------------------------

def _existing_objects(model_cls: Any) -> List[Dict[str, Any]]:
    """Список типов (шаблонов) для select в модалке создания."""
    result = []
    qs = model_cls.objects.all().order_by(
        "category", "subcategory", "short_name", "designation"
    )
    for obj in qs:
        label = (
            f"{obj.short_name} [{obj.designation}]"
            if obj.short_name
            else obj.designation
        )
        result.append({
            "value": obj.id,
            "label": label,
            "group": obj.get_category_display() or "Без категории",
        })
    return result


def _device_templates() -> List[Dict[str, Any]]:
    return _existing_objects(DeviceTemplate)


def _component_templates() -> List[Dict[str, Any]]:
    return _existing_objects(ComponentTemplate)

_CHOICE_CONSTANTS = {
    "DEVICE_STATUS_CHOICES": DEVICE_STATUS_CHOICES,
    "DOC_TYPE_CHOICES": DOC_TYPE_CHOICES,  # <-- добавить
}

REGISTRY: Dict[str, Callable[[], List[Any]]] = {
    # Сотрудники
    "btk_employees": _btk_employees,

    # Типы изделий для создания экземпляра
    "device_templates":    _device_templates,
    "component_templates": _component_templates,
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
from typing import Any, Callable, Dict, List, Optional

from core_editor.sources import build_sources, clear_cache
from production.constants import DEVICE_STATUS_CHOICES
from staff.models import Employee


def get_employees_queryset(role: Optional[str] = None):
    """Возвращает QuerySet сотрудников (для админки и проверки при сохранении)."""
    qs = Employee.objects.all().order_by("full_name")
    if role:
        return qs.filter(role=role)
    return qs


def _employees_for_role(role_code: str) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for emp in get_employees_queryset(role_code).values("id", "full_name"):
        result.append({"value": emp["id"], "label": emp["full_name"]})
    return result


def _btk_employees() -> List[Dict[str, Any]]:
    return _employees_for_role("btk")


def _status_choices() -> List[Dict[str, str]]:
    result: List[Dict[str, str]] = []
    for code, label in DEVICE_STATUS_CHOICES:
        result.append({"value": code, "label": str(label)})
    return result


# Реестр для core_editor: общий список БТК + отдельный источник на каждую роль из Employee
REGISTRY: Dict[str, Callable[[], List[Any]]] = {
    "btk_employees": _btk_employees,
    "device_statuses": _status_choices,
}

for _role_code, _role_label in Employee.ROLE_CHOICES:
    REGISTRY[f"role_{_role_code}"] = lambda r=_role_code: _employees_for_role(r)


def get_sources() -> Dict[str, List[Any]]:
    """Возвращает все справочники из кэша для фронтенда production."""
    return build_sources(REGISTRY)


def invalidate_sources_cache() -> None:
    clear_cache()
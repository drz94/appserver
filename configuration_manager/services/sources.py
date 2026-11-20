"""Источники данных для configuration_manager."""

from typing import Any, Dict, List

from passport_manager.models import DeviceTemplate
from core_editor.sources import build_sources


def _device_label(dev: Any) -> str:
    if dev.short_name:
        return f"{dev.short_name} [{dev.designation}]"
    return dev.designation


def _available_devices() -> List[Dict[str, Any]]:
    """Приборы из passport_manager для модалки создания конфигурации."""
    devs = DeviceTemplate.objects.all().order_by("category", "designation")
    result: List[Dict[str, Any]] = []
    for dev in devs:
        item = {
            "value": dev.id,
            "label": _device_label(dev),
        }
        result.append(item)
    return result


REGISTRY = {
    "available_devices": _available_devices,
}


def get_sources() -> Dict[str, List[Any]]:
    return build_sources(REGISTRY)
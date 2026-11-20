"""Профиль редактора конфигураций.

Описывает: модели, схему настроек, источники, дефолтные значения.
Вся специфика configuration_manager — здесь, не во views.
"""

from dataclasses import dataclass
from typing import Any, Dict, List

from configuration_manager.models import DeviceCalculationConfig
from configuration_manager import json_utils


def default_for(spec: Dict[str, Any]) -> Any:
    """Дефолтное значение по описанию поля схемы."""
    if "default" in spec:
        return spec["default"]
    if spec.get("type") == "array":
        return []
    if spec.get("enum"):
        return spec["enum"][0]
    return ""


@dataclass(frozen=True)
class ConfigProfile:
    model: type
    schema: Dict[str, Any]

    def properties(self) -> Dict[str, Any]:
        return self.schema.get("properties", {})

    def default_settings(self, device: Any) -> Dict[str, Any]:
        """Собирает settings по умолчанию из схемы + подставляет DevType."""
        props = self.properties()
        result: Dict[str, Any] = {}
        controllers: Dict[str, Any] = {}

        for key, spec in props.items():
            if key == "DevType":
                val = device.designation
            elif key == "ConfigName":
                continue
            else:
                val = default_for(spec)

            result[key] = val
            if "id" in spec:
                controllers[spec["id"]] = val

        for key, spec in props.items():
            ctrl_id = spec.get("controlled_by")
            if spec.get("type") == "array" and ctrl_id in controllers:
                try:
                    count = int(controllers[ctrl_id])
                except (TypeError, ValueError):
                    count = 0
                result[key] = [""] * count

        return result

    def serialize(self, cfg: Any) -> Dict[str, Any]:
        """Настройки + вычисляемые поля для фронта."""
        if cfg.settings:
            data = dict(cfg.settings)
        else:
            data = {}
        data["DevType"] = cfg.device_template.designation
        data["ConfigName"] = cfg.name
        return data

    def form_fields(self) -> List[Dict[str, Any]]:
        """Преобразует JSON-схему в список полей для window.createForm."""
        fields: List[Dict[str, Any]] = [
            {
                "key": "DevType",
                "title": "Децимальный номер",
                "type": "text",
                "readonly": True,
            },
            {
                "key": "ConfigName",
                "title": "Название конфигурации",
                "type": "text",
                "required": True,
            },
        ]

        for key, spec in self.properties().items():
            if key in ("DevType", "ConfigName"):
                continue

            item: Dict[str, Any] = {
                "key": key,
                "title": spec.get("title", key),
            }

            if "enum" in spec:
                item["type"] = "radio"
                item["options"] = spec["enum"]
                item["valueType"] = spec.get("type", "string")
                if "id" in spec:
                    item["id"] = spec["id"]
            elif spec.get("type") == "array":
                item["type"] = "dynamic_array"
                item["itemPlaceholder"] = "Ось"
                if "controlled_by" in spec:
                    item["controlled_by"] = spec["controlled_by"]
            else:
                item["type"] = "integer" if spec.get("type") == "integer" else "text"

            fields.append(item)

        return fields


CONFIG_PROFILE = ConfigProfile(
    model=DeviceCalculationConfig,
    schema=json_utils.read_schema(),
)
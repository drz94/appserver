"""Декларативная схема полей карточки экземпляра в производстве."""

from typing import Any, Dict, List


def device_instance_fields() -> List[Dict[str, Any]]:
    return [
        {"key": "template_id", "title": "Тип прибора", "type": "fk", "target": "self", "source": "device_templates", "required": True, "create_only": True},
        {"key": "designation", "title": "Децимальный номер", "type": "text", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Заводской номер", "type": "text", "target": "self", "required": True},
        {"key": "status", "title": "Статус", "type": "enum", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Дата начала сборки", "type": "date", "target": "self", "readonly": True},
        {"key": "updated_at", "title": "Последнее изменение", "type": "date", "target": "self", "readonly": True},
    ]


def component_instance_fields() -> List[Dict[str, Any]]:
    return [
        {"key": "template_id", "title": "Тип компонента", "type": "fk", "target": "self", "source": "component_templates", "required": True, "create_only": True},
        {"key": "designation", "title": "Децимальный номер", "type": "text", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Заводской номер", "type": "text", "target": "self", "required": True},
        {"key": "status", "title": "Статус", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Дата начала сборки", "type": "date", "target": "self", "readonly": True},
        {"key": "updated_at", "title": "Последнее изменение", "type": "date", "target": "self", "readonly": True},
    ]

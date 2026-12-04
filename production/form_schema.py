"""Декларативная схема полей карточки экземпляра в производстве."""

from typing import Any, Dict, List


def device_instance_fields() -> List[Dict[str, Any]]:
    return [
        {
            "key": "category",
            "title": "Категория",
            "type": "enum",
            "target": None,
            "source": "DEVICE_CATEGORY_CHOICES",  # или COMPONENT_CATEGORY_CHOICES
            "create_only": True,
            "affects": {"field": "subcategory", "filter_by": "category"},
        },
        {
            "key": "subcategory",
            "title": "Подкатегория",
            "type": "enum",
            "target": None,
            "source": "DEVICE_SUBCATEGORY_CHOICES",  # или COMPONENT_SUBCATEGORY_CHOICES
            "depends_on": "category",
            "create_only": True,
            "affects": {"field": "template_id", "filter_by": "subcategory"},
        },
        {
            "key": "template_id",
            "title": "Тип прибора",  # или "Тип компонента"
            "type": "fk",
            "target": "self",
            "source": "device_templates",  # или "component_templates"
            "depends_on": "subcategory",
            "required": True,
            "create_only": True,
        },
        {"key": "designation", "title": "Децимальный номер", "type": "text", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Зав. №", "type": "text", "target": "self", "required": True,
         "placeholder": "26001-26020, 260030"},
        {"key": "status", "title": "Статус", "type": "enum", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Дата создания", "type": "date", "target": "self"},
        {"key": "updated_at", "title": "Последнее изменение", "type": "date", "target": "self", "readonly": True},
    ]


def component_instance_fields() -> List[Dict[str, Any]]:
    return [
        {
            "key": "category",
            "title": "Категория",
            "type": "enum",
            "target": None,
            "source": "COMPONENT_CATEGORY_CHOICES",  # или COMPONENT_CATEGORY_CHOICES
            "create_only": True,
            "affects": {"field": "subcategory", "filter_by": "category"},
        },
        {
            "key": "subcategory",
            "title": "Подкатегория",
            "type": "enum",
            "target": None,
            "source": "COMPONENT_SUBCATEGORY_CHOICES",  # или COMPONENT_SUBCATEGORY_CHOICES
            "depends_on": "category",
            "create_only": True,
            "affects": {"field": "template_id", "filter_by": "subcategory"},
        },
        {
            "key": "template_id",
            "title": "Тип компонента",  # или "Тип компонента"
            "type": "fk",
            "target": "self",
            "source": "component_templates",  # или "component_templates"
            "depends_on": "subcategory",
            "required": True,
            "create_only": True,
        },
        {"key": "designation", "title": "Децимальный номер", "type": "text", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Зав. №", "type": "text", "target": "self", "required": True,
         "placeholder": "26001-26020, 260030"},
        {"key": "status", "title": "Статус", "type": "enum", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Дата создания", "type": "date", "target": "self"},
        {"key": "updated_at", "title": "Последнее изменение", "type": "date", "target": "self", "readonly": True},
    ]
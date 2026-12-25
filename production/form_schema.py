"""Декларативная схема полей карточки экземпляра в производстве."""

from typing import Any, Dict, List


def device_instance_fields() -> List[Dict[str, Any]]:
    return [
        {
            "key": "category",
            "title": "Категория",
            "type": "enum",
            "target": None,
            "source": "DEVICE_CATEGORY_CHOICES", 
            "create_only": True,
            "affects": {"field": "subcategory", "filter_by": "category"},
        },
        {
            "key": "subcategory",
            "title": "Подкатегория",
            "type": "enum",
            "target": None,
            "source": "DEVICE_SUBCATEGORY_CHOICES", 
            "depends_on": "category",
            "create_only": True,
            "affects": {"field": "template_id", "filter_by": "subcategory"},
        },
        {
            "key": "template_id",
            "title": "Тип прибора",  
            "type": "fk",
            "target": "self",
            "source": "device_templates",
            "depends_on": "subcategory",
            "required": True,
            "create_only": True,
        },
        {"key": "designation", "title": "Децимальный номер", "type": "string", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Зав. №", "type": "string", "target": "self", "required": True,
         "placeholder": "26001-26020, 260030"},
        {"key": "status", "title": "Статус", "type": "enum", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Прибор создан", "type": "date", "target": "self", "readonly": True},
        {"key": "status_changed_at", "title": "Статус изменён", "type": "date", "target": "self",
         "readonly": True},
        {"key": "last_operation_date", "title": "Дата последней операции", "type": "date", "target": None,
         "readonly": True},
        {
            "key": "broken_description",
            "title": "Описание неисправности",
            "type": "string",
            "target": "self",
            "placeholder": "-",
            "visible_when": {"field": "status", "equals": "broken"},
        },
    ]


def component_instance_fields() -> List[Dict[str, Any]]:
    return [
        {
            "key": "category",
            "title": "Категория",
            "type": "enum",
            "target": None,
            "source": "COMPONENT_CATEGORY_CHOICES", 
            "create_only": True,
            "affects": {"field": "subcategory", "filter_by": "category"},
        },
        {
            "key": "subcategory",
            "title": "Подкатегория",
            "type": "enum",
            "target": None,
            "source": "COMPONENT_SUBCATEGORY_CHOICES",  
            "depends_on": "category",
            "create_only": True,
            "affects": {"field": "template_id", "filter_by": "subcategory"},
        },
        {
            "key": "template_id",
            "title": "Тип компонента",  
            "type": "fk",
            "target": "self",
            "source": "component_templates",  
            "depends_on": "subcategory",
            "required": True,
            "create_only": True,
        },
        {"key": "designation", "title": "Децимальный номер", "type": "string", "target": "template", "readonly": True},
        {"key": "serial_number", "title": "Зав. №", "type": "string", "target": "self", "required": True,
         "placeholder": "26001-26020, 260030"},
        {"key": "status", "title": "Статус", "type": "enum", "target": "self", "source": "DEVICE_STATUS_CHOICES"},
        {"key": "created_at", "title": "Компонент создан", "type": "date", "target": "self", "readonly": True},
        {"key": "status_changed_at", "title": "Статус изменён", "type": "date", "target": "self",
         "readonly": True},
        {"key": "last_operation_date", "title": "Дата последней операции", "type": "date", "target": None,
         "readonly": True},
    ]
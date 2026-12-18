"""Декларативное описание таблиц конфигурации — список спецификаций,
как passport_tables_schema() / production_tables_schema().

Используется для презентации (core_editor.tables.enrich_table_schemas)
и для нормализации строк в services/tables.py.
core extract_tables/save_tables здесь не применяются: строки лежат в JSON
(cfg.settings и DeviceSspConfig.packet), а не в related-моделях.

Числовые колонки: type="text" (редактируемый инпут с placeholder) +
valueType="integer" — приведение к int, min/max и required делает сервер.
width обязателен: таблица рендерится с table-layout: fixed.
"""
from configuration_manager.constants import (
    CHANNEL_OPTIONS,
    DATA_TYPE_OPTIONS,
    OUTPUT_TYPE_OPTIONS,
)


def configuration_tables_schema() -> list:
    return [
        {
            "key": "ssp_packet",
            "title": "Технологический режим (SSP)",
            "ui": {
                "emptyText": "Введите первый адрес",
            },
            "columns": [
                {
                    "key": "output_type", "title": "Название", "width": "26%",
                    "type": "select", "options": OUTPUT_TYPE_OPTIONS, "required": True,
                },
                {
                    "key": "channel", "title": "Канал", "width": "14%",
                    "type": "select", "options": CHANNEL_OPTIONS, "default": "none",
                },
                {
                    "key": "address", "title": "Адрес", "width": "14%",
                    "type": "text", "valueType": "integer", "inputmode": "numeric",
                    "placeholder": "1", "required": True,
                },
                {
                    "key": "data_type", "title": "Тип данных", "width": "26%",
                    "type": "select", "options": DATA_TYPE_OPTIONS, "default": "int",
                },
                {
                    "key": "scale_factor", "title": "Масштабный коэфф.", "width": "20%",
                    "type": "text", "placeholder": "1.0",
                },
            ],
        },
        {
            "key": "standard_packet",
            "title": "Штатный режим",
            "ui": {
                "emptyText": "Введите название выхода",
            },
            "columns": [
                {
                    "key": "output_type", "title": "Название", "width": "30%",
                    "type": "select", "options": OUTPUT_TYPE_OPTIONS, "required": True,
                },
                {
                    "key": "channel", "title": "Канал", "width": "18%",
                    "type": "select", "options": CHANNEL_OPTIONS, "default": "none",
                },
                {
                    "key": "data_type", "title": "Тип данных", "width": "30%",
                    "type": "select", "options": DATA_TYPE_OPTIONS, "default": "int",
                },
                {
                    "key": "significant_bits", "title": "Значимых бит", "width": "22%",
                    "type": "text", "valueType": "integer", "inputmode": "numeric",
                    "placeholder": "32", "min": 1, "max": 64, "default": 32,
                },
            ],
        },
    ]


def get_configuration_table_schemas() -> dict:
    """Совместимость со старыми потребителями: словарь схем по ключу таблицы."""
    return {
        spec["key"]: {
            "title": spec["title"],
            "columns": spec["columns"],
            "ui": spec.get("ui", {}),
        }
        for spec in configuration_tables_schema()
    }
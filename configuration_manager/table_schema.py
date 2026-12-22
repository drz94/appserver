"""Декларативное описание таблиц конфигурации — список спецификаций,
как passport_tables_schema() / production_tables_schema().

Используется для презентации (core_editor.tables.enrich_table_schemas)
и для нормализации строк в services/tables.py.
core extract_tables/save_tables здесь не применяются: строки лежат в JSON
(cfg.settings и DeviceSspConfig.packet), а не в related-моделях.

Числовые колонки: type="text" (редактируемый инпут с placeholder) +
valueType="integer" | valueType="number" — приведение, min/max и required
делает сервер. width обязателен: таблица рендерится с table-layout: fixed.
"""
from configuration_manager.constants import (
    CHANNEL_OPTIONS,
    DATA_TYPE_OPTIONS,
    OUTPUT_TYPE_OPTIONS,
)


def configuration_tables_schema() -> list:
    w = [20, 10, 10, 20, 40]
    return [
        {
            "key": "ssp_packet",
            "title": "Технологический режим (SSP)",
            "ui": {
                "emptyText": "Добавить адрес",
            },
            "columns": [
                {
                    "key": "ssp_name", "title": "Название", "width": f"{w[0]}%",
                    "type": "select", "options": OUTPUT_TYPE_OPTIONS, "required": True,
                },
                {
                    "key": "ssp_channel", "title": "Канал", "width": f"{w[1]}%",
                    "type": "select", "options": CHANNEL_OPTIONS, "default": "none",
                },
                {
                    "key": "ssp_address", "title": "Адрес", "width": f"{w[2]}%",
                    "type": "text", "valueType": "integer", "inputmode": "numeric",
                    "placeholder": "1", "required": True,
                },
                {
                    "key": "ssp_data_type", "title": "Тип данных", "width": f"{w[3]}%",
                    "type": "select", "options": DATA_TYPE_OPTIONS, "default": "int",
                },
                {
                    "key": "ssp_scale_factor", "title": "Масштабный коэфф.", "width": f"{w[4]}%",
                    "type": "text", "valueType": "number",
                    "placeholder": "1.0",
                },
            ],
        },
        {
            "key": "standard_packet",
            "title": "Штатный режим",
            "ui": {
                "emptyText": "Добавить",
            },
            "columns": [
                {
                    "key": "packet_name", "title": "Название", "width": f"{w[0]}%",
                    "type": "select", "options": OUTPUT_TYPE_OPTIONS, "required": True,
                },
                {
                    "key": "packet_channel", "title": "Канал", "width": f"{w[1]}%",
                    "type": "select", "options": CHANNEL_OPTIONS, "default": "none",
                },
                {
                    "key": "packet_data_type", "title": "Тип данных", "width": f"{w[2]}%",
                    "type": "select", "options": DATA_TYPE_OPTIONS, "default": "int",
                },
                {
                    "key": "packet_significant_bits", "title": "Значимых бит", "width": f"{w[3]}%",
                    "type": "text", "valueType": "integer", "inputmode": "numeric",
                    "placeholder": "32", "min": 1, "max": 64, "default": 32,
                },
                {
                    "key": "packet_default", "title": "Значение", "width": f"{w[4]}%",
                    "type": "text", "default": "",
                },
            ],
        },
    ]



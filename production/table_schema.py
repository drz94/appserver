"""Декларативное описание таблиц производства."""
from typing import Any, Dict, List

from core_editor.tables import col_from_field
from passport_manager.models import PassportAttachment
from production.models import DeviceDocument, PassportExtraField, PassportRow, RouteSheetRow

w = [6, 15, 64, 15]


def production_tables_schema(obj_type: str) -> List[Dict[str, Any]]:
    owner_fk = "device" if obj_type == "device" else "component"

    tables: List[Dict[str, Any]] = [
        # Паспорт (только чтение, отметки о выполнении)
        {
            "key": "passport",
            "title": "Паспорт",
            "owner": "passport",
            "model": PassportRow,
            "related_name": "rows",
            "template_fk": "passport",
            "order_by": ("order", "id"),
            "require_keys": ("operation",),
            "ui": {
                "emptyText": "В паспорте нет операций",
                "mergeByKey": "order",
                "mergeColumns": ["order", "operation"],
                "allowAddDelete": False,
                "readonly": True,
                "completion": True,
            },
            "columns": [
                col_from_field(PassportRow, "order",     f"{w[0]}%", "readonly"),
                col_from_field(PassportRow, "operation", f"{w[1]}%", "readonly"),
                col_from_field(PassportRow, "content",   f"{w[2]}%", "readonly"),
                col_from_field(PassportRow, "norm",      f"{w[3]}%", "readonly"),
            ],
        },
    ]

    tables.append({
        "key": "extra",
        "title": "Дополнительные поля паспорта",
        "owner": "passport",
        "model": PassportExtraField,
        "related_name": "extra_fields",
        "template_fk": "passport",
        "order_by": ("id",),
        "require_keys": ("name",),
        "ui": {"emptyText": "Отсутствуют", "allowAddDelete": False},
        "columns": [
            {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
            col_from_field(PassportExtraField, "name",  f"{w[1]}%",        "readonly"),
            col_from_field(PassportExtraField, "value", f"{w[2] + w[3]}%", "text"),
        ],
    })

        # Сопроводительный лист — сразу под паспортом, только у прибора
    if obj_type == "device":
        tables.append({
            "key": "route_sheet",
            "title": "Сопроводительный лист",
            "owner": "instance",
            "model": RouteSheetRow,
            "related_name": "route_rows",
            "template_fk": "device",
            "order_by": ("order", "id"),
            "require_keys": ("operation",),
            "ui": {"emptyText": "Записей нет. Добавьте первую."},
            "columns": [
                {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
                col_from_field(RouteSheetRow, "operation", f"{w[1] + w[2] / 2}%", "textarea"),
                col_from_field(RouteSheetRow, "responsible_role", f"{w[2] / 2}%", "select",
                               source="RESPONSIBLE_ROLE_CHOICES"),
                {"key": "executor_id", "title": "ФИО", "width": f"{w[3]}%",
                 "type": "select", "source": "employees_all", "default": None,
                 "requireParentKeys": ["responsible_role"],
                 "source_map": "employees_by_role"},
                col_from_field(RouteSheetRow, "date", "15%", "date", default=None),
            ],
        })
    
    tables.append({
        "key": "attachments",
        "title": "Конструкторская документация",
        "owner": "template_passport",
        "model": PassportAttachment,
        "related_name": "attachments",
        "order_by": ("attach_type", "id"),
        "ui": {
            "emptyText": "Отсутствует",
            "mergeByKey": "attach_type",
            "mergeColumns": ["attach_type"],
            "sortByChoices": "attach_type",
            "readonly": True,
            "fileClickHandler": "openAttachment",
        },
        "columns": [
            {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
            col_from_field(PassportAttachment, "attach_type", f"{w[1]}%", "select", source="DOC_TYPE_CHOICES"),
            col_from_field(PassportAttachment, "url",         f"{w[2]}%", "filedialog"),
            col_from_field(PassportAttachment, "note",        f"{w[3]}%", "textarea"),
        ],
    })

    # Дополнительные документы — у прибора И у компонента
    tables.append({
        "key": "documents",
        "title": "Дополнительные документы",
        "owner": "instance",
        "model": DeviceDocument,
        "related_name": "documents",
        "template_fk": owner_fk,          # ← device | component
        "order_by": ("id",),
        "require_keys": ("url",),
        "ui": {
            "emptyText": "Документов нет. Добавьте первый.",
            "fileClickHandler": "openAttachment",
            "downloadUrlKey": "download_document",
            "browseUrlKey": "browse_attachments",
            "mergeByKey": "attach_type",
            "mergeColumns": ["attach_type"],
            "sortByChoices": "attach_type",
        },
        "columns": [
            {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
            col_from_field(DeviceDocument, "attach_type", f"{w[1]}%", "select", source="DOC_TYPE_CHOICES"),
            col_from_field(DeviceDocument, "url",         f"{w[2]}%", "filedialog"),
            col_from_field(DeviceDocument, "note",        f"{w[3]}%", "textarea"),
        ],
    })

    return tables
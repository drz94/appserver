"""Декларативное описание дочерних таблиц паспорта."""

from core_editor.tables import col_from_field
from passport_manager.constants import OPERATION_NAMES_FOR_PASSPORT
from passport_manager.models import (
    PassportAttachment,
    PassportTemplateExtraField,
    PassportTemplateRow,
)


def _role_options():
    field = PassportTemplateRow._meta.get_field("responsible_role")
    return [{"value": code, "label": label} for code, label in field.get_filtered_choices()]


def passport_tables_schema():
    w = [6, 15, 44, 15, 13, 7]
    return [
        {
            "key": "passport",
            "title": "Паспорт",
            "model": PassportTemplateRow,
            "related_name": "rows",
            "order_by": ("id",),
            "require_keys": ("operation", "content"),
            "ui": {
                "emptyText": "В паспорте нет операций",
                "mergeByKey": "order",
                "mergeColumns": ["order", "operation"],
            },
            "columns": [
                col_from_field(PassportTemplateRow, "order", f"{w[0]}%", "textarea"),
                col_from_field(PassportTemplateRow, "operation", f"{w[1]}%", "select", options=OPERATION_NAMES_FOR_PASSPORT),
                col_from_field(PassportTemplateRow, "content", f"{w[2]}%", "textarea"),
                col_from_field(PassportTemplateRow, "norm", f"{w[3]}%", "text"),
                col_from_field(PassportTemplateRow, "responsible_role", f"{w[4]}%", "select", options=_role_options()),
                col_from_field(PassportTemplateRow, "btk_required", f"{w[5]}%", "checkbox"),
            ],
        },
        {
            "key": "extra",
            "title": "Дополнительные поля",
            "model": PassportTemplateExtraField,
            "related_name": "extra_fields",
            "order_by": ("id",),
            "require_keys": ("name",),
            "ui": {
                "emptyText": "Отсутствуют",
            },
            "columns": [
                {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
                col_from_field(PassportTemplateExtraField, "name", f"{w[1]}%", "textarea"),
                col_from_field(PassportTemplateExtraField, "default_value", f"{w[2]+w[3]+w[4]+w[5]}%", "textarea"),
            ],
        },
        {
            "key": "attachments",
            "title": "Конструкторская документация",
            "model": PassportAttachment,
            "related_name": "attachments",
            "order_by": ("attach_type", "id"),
            "skip_if_empty": "url",
            "ui": {
                "emptyText": "Отсутствует",
                "mergeByKey": "attach_type",
                "mergeColumns": ["attach_type"],
                "sortBy": "attach_type",
                "browseUrlKey": "browse_attachments",
                "fileClickHandler": "openAttachment",
            },
            "columns": [
                {"key": "order", "title": "№", "width": f"{w[0]}%", "type": "order"},
                col_from_field(PassportAttachment, "attach_type", f"{w[1]}%", "select", source="DOC_TYPE_CHOICES"),
                col_from_field(PassportAttachment, "url", f"{w[2]}%", "filedialog"),
                col_from_field(PassportAttachment, "note", f"{w[3]+w[4]+w[5]}%", "textarea"),
            ],
        },
    ]
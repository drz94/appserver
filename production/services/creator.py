"""Создание и обслуживание рабочего паспорта экземпляра.

Аналог passport_manager/services/passport_creator.py: всё, что касается
появления паспорта и его шапки, живёт здесь, а не в CRUD-оркестраторе.
Импортируется и из service, и из signals (post_save при создании изделия).
"""
from typing import Any

from production.models import Passport, PassportExtraField, PassportRow
from production.services.ui import passport_title


def init_passport_from_template(obj: Any, obj_type: str) -> Passport:
    """Создаёт рабочий паспорт и копирует в него операции и доп. поля из шаблона."""
    tpl = obj.template.passport_template
    passport = Passport.objects.create(
        device=obj if obj_type == "device" else None,
        component=obj if obj_type == "component" else None,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=passport_title(obj, obj_type),
        serial_main=obj.serial_number,
    )
    if not tpl:
        return passport

    # Копируем строки операций
    rows = [
        PassportRow(
            passport=passport,
            device=obj if obj_type == "device" else None,
            component=obj if obj_type == "component" else None,
            order=r.order,
            operation=r.operation,
            content=r.content,
            norm=r.norm,
            responsible_role=r.responsible_role,
        )
        for r in tpl.rows.all().order_by("order", "id")
    ]
    if rows:
        PassportRow.objects.bulk_create(rows)

    # Копируем доп. поля (default_value шаблона → value экземпляра)
    extras = [
        PassportExtraField(passport=passport, name=ef.name, value=ef.default_value)
        for ef in tpl.extra_fields.all().order_by("id")
    ]
    if extras:
        PassportExtraField.objects.bulk_create(extras)

    return passport


def get_or_create_passport(obj: Any, obj_type: str) -> Passport:
    """Последний паспорт изделия или новый из шаблона.

    Страховка для записей, созданных до появления сигнала post_save.
    """
    return (
        obj.passports.order_by("-id").first()
        or init_passport_from_template(obj, obj_type)
    )


def sync_passport_header(passport: Passport, obj: Any, obj_type: str) -> None:
    """Держит title и serial_main паспорта в согласии с изделием."""
    new_title = passport_title(obj, obj_type)
    update_fields = []
    if passport.serial_main != obj.serial_number:
        passport.serial_main = obj.serial_number
        update_fields.append("serial_main")
    if passport.title != new_title:
        passport.title = new_title
        update_fields.append("title")
    if update_fields:
        passport.save(update_fields=update_fields)
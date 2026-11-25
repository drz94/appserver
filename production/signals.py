"""Сигналы автоматического создания рабочего паспорта при запуске изделия в производство."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from production.models import (
    ComponentInstance,
    DeviceInstance,
    Passport,
    PassportExtraField,
    PassportRow,
)


def _populate_passport_from_template(passport, tpl, component=None, device=None):
    """Копирует строки операций и дополнительные поля из шаблона в рабочий паспорт."""
    if not tpl:
        return

    rows_to_create = []
    for r in tpl.rows.all():
        rows_to_create.append(
            PassportRow(
                passport=passport,
                component=component,
                device=device,
                order=r.order,
                operation=r.operation,
                content=r.content,
                norm=r.norm,
                responsible_role=r.responsible_role,
            )
        )
    if rows_to_create:
        PassportRow.objects.bulk_create(rows_to_create)

    extra_to_create = []
    for ef in tpl.extra_fields.all():
        extra_to_create.append(
            PassportExtraField(
                passport=passport,
                name=ef.name,
                value=ef.default_value,
            )
        )
    if extra_to_create:
        PassportExtraField.objects.bulk_create(extra_to_create)


@receiver(post_save, sender=ComponentInstance)
def create_passport_for_component(sender, instance, created, **kwargs):
    if not created:
        return

    tpl = getattr(instance.template, "passport_template", None)
    name = instance.template.short_name or instance.template.designation

    passport = Passport.objects.create(
        component=instance,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=f"Технологический паспорт изготовления {name}",
        serial_main=instance.serial_number,
    )
    _populate_passport_from_template(passport, tpl, component=instance)


@receiver(post_save, sender=DeviceInstance)
def create_passport_for_device(sender, instance, created, **kwargs):
    if not created:
        return

    tpl = getattr(instance.template, "passport_template", None)
    name = instance.template.short_name or instance.template.designation

    passport = Passport.objects.create(
        device=instance,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=f"Технологический паспорт изготовления {name}",
        serial_main=instance.serial_number,
    )
    _populate_passport_from_template(passport, tpl, device=instance)


@receiver(post_save, sender=PassportRow)
def passport_updated_at(sender, instance, **kwargs):
    """Обновляет updated_at паспорта при изменении любой строки."""
    if instance.passport_id:
        instance.passport.save(update_fields=["updated_at"])

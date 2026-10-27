from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import ComponentInstance, DeviceInstance, Passport, PassportRow


@receiver(post_save, sender=ComponentInstance)
def create_passport_for_component(sender, instance, created, **kwargs):
    if not created:
        return

    tpl = getattr(instance.template, 'passport_template', None)

    p = Passport.objects.create(
        component=instance,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=f"Технологический паспорт изготовления {instance.template.name}",
        serial_main=instance.serial_number,
    )

    if tpl:
        for r in tpl.rows.all():
            PassportRow.objects.create(
                passport=p,
                component=instance,
                order=r.order,
                operation=r.operation,
                content=r.content,
                norm=r.norm,
            )


@receiver(post_save, sender=DeviceInstance)
def create_passport_for_device(sender, instance, created, **kwargs):
    if not created:
        return

    tpl = getattr(instance.template, 'passport_template', None)

    p = Passport.objects.create(
        device=instance,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title= f"Технологический паспорт изготовления {instance.template.device_key}",
        serial_main=instance.serial_number,
    )

    if tpl:
        for r in tpl.rows.all():
            PassportRow.objects.create(
                passport=p,
                device=instance,
                order=r.order,
                operation=r.operation,
                content=r.content,
                norm=r.norm,
            )

@receiver(post_save, sender=PassportRow)
def passport_updated_at(sender, instance, **kwargs):
    """Обновить updated_at паспорта при изменении любой строки"""
    if instance.passport_id:
        instance.passport.save(update_fields=['updated_at'])
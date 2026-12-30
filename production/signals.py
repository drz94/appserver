"""Сигналы производства.

Единственная точка автосоздания рабочего паспорта — post_save экземпляра:
срабатывает при любом пути создания (production UI, admin, shell).
Наполнение делегируется production_service._init_passport_from_template,
чтобы не дублировать логику копирования шаблона.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from production.models import ComponentInstance, DeviceInstance, PassportRow


@receiver(post_save, sender=ComponentInstance)
def create_passport_for_component(sender, instance, created, **kwargs):
    if kwargs.get("raw"):
        return 
    if not created:
        return
    from production.services.factory import init_passport_from_template
    init_passport_from_template(instance, "component")


@receiver(post_save, sender=DeviceInstance)
def create_passport_for_device(sender, instance, created, **kwargs):
    if kwargs.get("raw"):
        return 
    if not created:
        return
    from production.services.factory import init_passport_from_template
    init_passport_from_template(instance, "device")


@receiver(post_save, sender=PassportRow)
def passport_updated_at(sender, instance, **kwargs):
    """Обновляет updated_at паспорта при изменении любой строки."""
    if instance.passport_id:
        instance.passport.save(update_fields=["updated_at"])


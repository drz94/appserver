from django.db import models
"""Через ForeignKey('passport_manager.DeviceTemplate', related_name='calc_configs') каждая конфигурация жёстко привязывается к основному справочнику приборов из passport_manager."""
class DeviceCalculationConfig(models.Model):
    """Вариант конфигурации для обсчёта конкретного типа прибора."""
    device_template = models.ForeignKey(
        'passport_manager.DeviceTemplate',
        on_delete=models.CASCADE,
        related_name='calc_configs',
        verbose_name="Тип прибора",
    )
    name = models.CharField(
        "Название конфигурации",
        max_length=100,
        default="Основная",
    )
    settings = models.JSONField(
        "Параметры обсчёта",
        default=dict,
        blank=True,
    )

    class Meta:
        verbose_name = "Конфигурация обсчёта"
        verbose_name_plural = "Конфигурации обсчёта"
        unique_together = [("device_template", "name")]

    def __str__(self):
        return f"{self.device_template.designation} - {self.name}"
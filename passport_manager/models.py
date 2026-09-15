from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from .constants import CATEGORY_CHOICES

class Passport(models.Model):
    component = models.ForeignKey(
        'production.ComponentInstance',   
        null=True, blank=True,
        on_delete=models.CASCADE,
        related_name='passports',
    )
    device = models.ForeignKey(
        'production.DeviceInstance',
        null=True, blank=True,
        on_delete=models.CASCADE,
        related_name='passports',
    )
    data       = models.JSONField("Данные паспорта", default=dict, blank=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Паспорт компонента"
        verbose_name_plural = "Паспорта компонентов"

    def __str__(self):
        who = self.component or self.device or "—"
        return f"Паспорт для {who}"
        
class DeviceTemplate(models.Model):
    NAMES_CHOICES = [
        ('1axis', 'Одноосники'),
        ('3axis', 'Трёхосники'),
        ('IMU', 'БЧЭ'),
        ('VOBIS', 'ВОБИС'),
        ('INS', 'БИНС'),
    ]
    device_key = models.CharField("Ключ прибора (напр., ПНСК40-014)", max_length=100, unique=True)
    name = models.CharField("Наименование (напр., ОИУС501)", max_length=100, blank=True)
    name_full = models.CharField("Полное наименование (Децимальный номер)", max_length=100, blank=True)
    device_type = models.CharField("Тип прибора",choices=NAMES_CHOICES, max_length=50, blank=True)
    components_spec = models.JSONField("Компоненты", default=dict, blank=True)
    settings = models.JSONField("Настройки для обсчёта", default=dict, blank=True)

    class Meta:
        verbose_name = "Шаблон прибора"
        verbose_name_plural = "Шаблоны приборов"

    def __str__(self):
        who = self.device_key or self.name or "Новый шаблон"
        return f"Паспорт для {who}"
        
class ComponentTemplate(models.Model):
    category  = models.CharField("Категория", max_length=20, choices=CATEGORY_CHOICES)
    name      = models.CharField("Короткое имя", max_length=100)
    name_full = models.CharField("Децимальный номер", max_length=100, blank=True)

    class Meta:
        verbose_name = "Тип компонента"
        verbose_name_plural = "Типы компонентов"
        unique_together = [("category", "name")]

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"
        
@receiver(post_save, sender=DeviceTemplate)
def sync_component_templates(sender, instance, **kwargs):
    spec = instance.components_spec or {}

    mapping = {
        "Оптика":            "optics",
        "Сборочные_единицы": "units",
    }

    for raw_cat, comps in spec.items():
        category = mapping.get(raw_cat)
        if not category:
            continue

        for comp_type, comp_info in comps.items():
            name = comp_info.get("name") or comp_type
            name_full = comp_info.get("name_full", "")

            # если такое имя уже есть — не создаём дубль
            ComponentTemplate.objects.update_or_create(
                category=category,
                name=name,
                defaults={"name_full": name_full},
            )
#passport_manager/models.py
from django.db import models
from .constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORY_CHOICES,
)


class PassportTemplate(models.Model):
    """
    список операций
    связи: OneToMany -> PassportTemplateRow.
    """
    version = models.PositiveIntegerField("Версия", default=1)
    created_at = models.DateField("Создан", null=True, blank=True)
    created_by = models.ForeignKey(
        'staff.Employee',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
        verbose_name="Разработал",
        limit_choices_to={'role__in': ['technologist', 'master']},
    )
    updated_at = models.DateField("Изменён", null=True, blank=True)
    updated_by = models.ForeignKey(
        'staff.Employee',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
        verbose_name="Внёс изменения",
        limit_choices_to={'role__in': ['technologist', 'master']},
    )

    class Meta:
        verbose_name = "Шаблон паспорта"
        verbose_name_plural = "Шаблоны паспортов"

    def __str__(self):
        owner = "—"
        if hasattr(self, 'device_template'):
            owner = self.device_template.short_name or self.device_template.designation
        elif hasattr(self, 'component_template'):
            owner = self.component_template.short_name or self.component_template.designation
        return f"Паспорт: {owner} (v{self.version})"


class PassportTemplateRow(models.Model):
    """
    Строка паспорта
    Связи: FK -> PassportTemplate
    """
    template = models.ForeignKey(
        PassportTemplate,
        on_delete=models.CASCADE,
        related_name='rows',
        verbose_name="Шаблон",
    )
    order     = models.PositiveIntegerField("№ п/п", default=1)
    operation = models.CharField("Наименование операции", max_length=200)
    content   = models.CharField("Содержание операции", max_length=500, blank=True)
    norm      = models.CharField("Значение по документации", max_length=200, blank=True, default='Соотв')

    class Meta:
        verbose_name = "Строку паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"


class DeviceTemplate(models.Model):
    """
    Спавочник из каких компонетов состоит прибор.
    Связи: OneToOne -> PassportTemplate (что делать при сборке).
    """
    category    = models.CharField(
        "Категория", choices=DEVICE_CATEGORY_CHOICES, max_length=20,
    )
    subcategory = models.CharField(
        "Подкатегория", choices=DEVICE_SUBCATEGORY_CHOICES, max_length=50, blank=True,
    )
    denotation  = models.CharField(
        "Обозначение", max_length=100, blank=True,
    )
    designation = models.CharField(
        "Децимальный номер", max_length=100, blank=False,unique=True,
    )
    short_name  = models.CharField(
        "Сокращённое наименование", max_length=100, blank=True,
    )

    components = models.ManyToManyField(
        'ComponentTemplate',
        blank=True,
        related_name='device_templates',
        verbose_name="Состав прибора",
    )
    settings = models.JSONField("Настройки для обсчёта", default=dict, blank=True)
    passport_template = models.OneToOneField(
        PassportTemplate,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='device_template',
        verbose_name="Паспорт прибора",
    )

    class Meta:
        verbose_name = "Тип прибора"
        verbose_name_plural = "Типы приборов"

    def __str__(self):
        name = self.short_name or self.designation
        extra = self.denotation or 'Новый'
        return f"{name} ({extra})"


class ComponentTemplate(models.Model):
    """
    Справочник типов компонентов, чтобы потом можно было их выбирать при создании
    Связи: OneToOne -> PassportTemplate.
    """
    category    = models.CharField(
        "Категория", choices=COMPONENT_CATEGORY_CHOICES, max_length=20, blank=True,
    )
    subcategory = models.CharField(
        "Подкатегория", choices=COMPONENT_SUBCATEGORY_CHOICES, max_length=50, blank=True,
    )
    designation = models.CharField(
        "Децимальный номер", max_length=100, unique=True, blank=False,
    )
    short_name  = models.CharField(
        "Сокращённое наименование", max_length=100, blank=True,
    )

    passport_template = models.OneToOneField(
        PassportTemplate,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='component_template',
        verbose_name="Паспорт компонента",
    )

    class Meta:
        verbose_name = "Тип компонента"
        verbose_name_plural = "Типы компонентов"
        unique_together = [("category", "subcategory", "short_name")]

    def __str__(self):
        return self.short_name or self.designation

#passport_manager/models.py
from django.db import models
from .constants import CATEGORY_CHOICES


class PassportTemplate(models.Model):
    """
    список операций
    связи: OneToOne <- ComponentTemplate / DeviceTemplate;
           OneToMany -> PassportTemplateRow.
    """
    component_template = models.OneToOneField(
        'ComponentTemplate',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='passport_template',
        verbose_name="Тип компонента",
    )
    device_template = models.OneToOneField(
        'DeviceTemplate',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='passport_template',
        verbose_name="Тип прибора",
    )

    title = models.CharField("Заголовок паспорта", max_length=200, blank=True)
    meta_schema = models.JSONField(
        "Схема доп. полей",
        default=list, blank=True,
        help_text='[{"key":"serial_ioe","label":"Зав. № ИОЭ"}, ...]'
    )
    version = models.PositiveIntegerField("Версия", default=1)
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    created_by = models.ForeignKey(
        'staff.Employee',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
        verbose_name="Разработал",
        limit_choices_to={'role__in': ['technologist', 'master']},
    )

    updated_at = models.DateTimeField("Изменён", auto_now=True)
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
        owner = self.component_template or self.device_template or "—"
        return f"{owner} (v{self.version})"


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
        verbose_name = "Строка паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"


class DeviceTemplate(models.Model):
    """
    Спавочник из каких компонетов состоит прибор.
    Связи: OneToOne -> PassportTemplate (что делать при сборке).
    """
    NAMES_CHOICES = [
        ('1axis', 'Одноосники'),
        ('3axis', 'Трёхосники'),
        ('IMU',   'БЧЭ'),
        ('VOBIS', 'ВОБИС'),
        ('INS',   'БИНС'),
    ]
    device_key  = models.CharField("Сокращённое наименование (напр., ПНСК40-014)", max_length=100, unique=True)
    name        = models.CharField("Наименование (напр., ОИУС501)", max_length=100, blank=True)
    name_full   = models.CharField("Децимальный номер", max_length=100, blank=True)
    device_type = models.CharField("Тип прибора", choices=NAMES_CHOICES, max_length=50, blank=True)
    components = models.ManyToManyField(
        'ComponentTemplate',
        blank=True,
        related_name='device_templates',
        verbose_name="Компоненты прибора",
    )
    settings        = models.JSONField("Настройки для обсчёта", default=dict, blank=True)

    class Meta:
        verbose_name = "Тип прибора"
        verbose_name_plural = "Типы приборов"

    def __str__(self):
        return f"{self.device_key} ({self.name or 'Новый шаблон'})"


class ComponentTemplate(models.Model):
    """
    Справочник типов компонентов, чтобы потом можно было их выбирать при создании
    Связи: OneToOne -> PassportTemplate.
    """
    category  = models.CharField("Категория", max_length=20, choices=CATEGORY_CHOICES)
    name      = models.CharField("Сокращённое наименование ", max_length=100)
    name_full = models.CharField("Децимальный номер", max_length=100, blank=True)

    class Meta:
        verbose_name = "Тип компонента"
        verbose_name_plural = "Типы компонентов"
        unique_together = [("category", "name")]

    def __str__(self):
        return f"{self.name}"

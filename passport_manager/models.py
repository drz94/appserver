from django.db import models
from .constants import CATEGORY_CHOICES


class PassportTemplate(models.Model):
    """
    список операций
    Связь: OneToOne с ComponentTemplate или DeviceTemplate.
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

    class Meta:
        verbose_name = "Шаблон паспорта"
        verbose_name_plural = "Шаблоны паспортов"

    def __str__(self):
        owner = self.component_template or self.device_template or "—"
        return f"Шаблон: {owner}"


class PassportTemplateRow(models.Model):
    """
    Строка паспорта
    """
    template = models.ForeignKey(
        PassportTemplate,
        on_delete=models.CASCADE,
        related_name='rows',
        verbose_name="Шаблон",
    )
    order     = models.PositiveIntegerField("№ п/п", default=1)
    operation = models.CharField("Наименование операции", max_length=200)
    content   = models.TextField("Содержание операции", blank=True)
    norm      = models.CharField("Значение по документации", max_length=200, blank=True)

    class Meta:
        verbose_name = "Строка шаблона"
        verbose_name_plural = "Строки шаблона"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"


# ============================================================
#  ТИПЫ КОМПОНЕНТОВ И ПРИБОРОВ (справочники)
# ============================================================

class DeviceTemplate(models.Model):
    NAMES_CHOICES = [
        ('1axis', 'Одноосники'),
        ('3axis', 'Трёхосники'),
        ('IMU',   'БЧЭ'),
        ('VOBIS', 'ВОБИС'),
        ('INS',   'БИНС'),
    ]
    device_key  = models.CharField("Ключ прибора (напр., ПНСК40-014)", max_length=100, unique=True)
    name        = models.CharField("Наименование (напр., ОИУС501)", max_length=100, blank=True)
    name_full   = models.CharField("Полное наименование (Децимальный номер)", max_length=100, blank=True)
    device_type = models.CharField("Тип прибора", choices=NAMES_CHOICES, max_length=50, blank=True)
    components_spec = models.JSONField("Компоненты", default=dict, blank=True)
    settings        = models.JSONField("Настройки для обсчёта", default=dict, blank=True)

    class Meta:
        verbose_name = "Шаблон прибора"
        verbose_name_plural = "Шаблоны приборов"

    def __str__(self):
        return f"{self.device_key} ({self.name or 'Новый шаблон'})"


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


# ============================================================
#  РЕАЛЬНЫЕ ПАСПОРТА (заполненные документы)
# ============================================================

class Passport(models.Model):
    """
    Заполненный паспорт конкретной железки (компонента или прибора).
    Создаётся автоматически из PassportTemplate при создании ComponentInstance/DeviceInstance.
    """
    component = models.ForeignKey(
        'production.ComponentInstance',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='passports',
        verbose_name="Компонент",
    )
    device = models.ForeignKey(
        'production.DeviceInstance',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='passports',
        verbose_name="Прибор",
    )

    title       = models.CharField("Заголовок паспорта", max_length=200, blank=True)
    serial_main = models.CharField("Заводской номер изделия", max_length=50, blank=True)
    meta        = models.JSONField("Доп. метаданные", default=dict, blank=True)
    # для МИОМ: {"serial_ioe": "55", "serial_pr": "77"}

    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Изменён", auto_now=True)

    class Meta:
        verbose_name = "Паспорт"
        verbose_name_plural = "Паспорта"

    def __str__(self):
        who = self.component or self.device or "—"
        return f"Паспорт для {who}"


class PassportRow(models.Model):
    passport = models.ForeignKey(
        Passport,
        on_delete=models.CASCADE,
        related_name='rows',
        verbose_name="Паспорт",
    )

    order     = models.PositiveIntegerField("№ п/п", default=1)
    operation = models.CharField("Наименование операции", max_length=200)
    content   = models.TextField("Содержание операции", blank=True)

    norm      = models.CharField("Значение по документации", max_length=200, blank=True)
    actual    = models.CharField("Значение фактическое",    max_length=200, blank=True)

    executor_name = models.CharField("ФИО исполнителя", max_length=200, blank=True)
    executor_date = models.DateField("Дата исполнителя", null=True, blank=True)

    btk_name = models.CharField("ФИО БТК", max_length=200, blank=True)
    btk_date = models.DateField("Дата БТК", null=True, blank=True)

    class Meta:
        verbose_name = "Строка паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"
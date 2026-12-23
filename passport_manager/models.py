#passport_manager/models.py
from django.db import models
from django import forms
from django.apps import apps
from .constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORY_CHOICES,
    DOC_TYPE_CHOICES
)
##вспомогательный класс
from django import forms
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models

class TemplateNaming(models.Model):
    """Общее имя шаблона: короткое имя, иначе децимальный номер."""
    class Meta:
        abstract = True

    @property
    def display_name(self) -> str:
        return self.short_name or self.designation

class ModelChoiceCharField(models.CharField):
    """CharField, который берёт choices из атрибута другой модели.

    Хранит source_model, choices_attr, limit_choices_to.
    Валидирует значение по списку допустимых choices.
    """

    def __init__(self, source_model, choices_attr="ROLE_CHOICES",
                 limit_choices_to=None, *args, **kwargs):
        self.source_model = source_model
        self.choices_attr = choices_attr
        self.limit_choices_to = limit_choices_to or {}
        super().__init__(*args, **kwargs)

    def get_filtered_choices(self):
        model = apps.get_model(self.source_model)
        all_choices = getattr(model, self.choices_attr, [])
        allowed = self.limit_choices_to.get("role__in")

        result = []
        for code, label in all_choices:
            if allowed is not None and code not in allowed:
                continue
            result.append((code, str(label)))
        return result

    def validate(self, value, model_instance):
        super().validate(value, model_instance)
        if value in ("", None):
            return
        valid_codes = [code for code, _ in self.get_filtered_choices()]
        if value not in valid_codes:
            raise ValidationError(
                f"Недопустимое значение «{value}» для поля {self.verbose_name}"
            )

    def formfield(self, **kwargs):
        kwargs.pop("max_length", None)
        choices = [("", "---------")] + self.get_filtered_choices()
        defaults = {
         "form_class": forms.TypedChoiceField,
         "choices": choices,
         "coerce": str,
         "empty_value": "",
        }
        defaults.update(kwargs)
        defaults["widget"] = forms.Select(choices=choices)
        return super(models.CharField, self).formfield(**defaults)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["source_model"] = self.source_model
        kwargs["choices_attr"] = self.choices_attr
        if self.limit_choices_to:
            kwargs["limit_choices_to"] = self.limit_choices_to
        return name, path, args, kwargs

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
            owner = self.device_template.display_name
        elif hasattr(self, 'component_template'):
            owner = self.component_template.display_name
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
    order = models.CharField("№ оп.", max_length=10, blank=True, default="")
    operation = models.CharField("Наименование операции", max_length=200)
    content   = models.CharField("Содержание операции", max_length=500, blank=True)
    norm      = models.CharField("Значение по документации", max_length=200, blank=True, default='Соотв')
    responsible_role = ModelChoiceCharField(
        source_model="staff.Employee",
        max_length=20,
        blank=True,
        default="",
        verbose_name="Исполнитель",
        limit_choices_to={
            "role__in": [
                "assembler_pcb",
                "assembler_mech",
                "assembler_dev",
                "tester",
                "optics",
                "master",
                "kitter",
                "technologist",
                "engineer",
            ]
        },
    )
    btk_required = models.BooleanField(
        "БТК", default=False
    )
    class Meta:
        verbose_name = "Строку паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"

class PassportTemplateExtraField(models.Model):
    """Дополнительные поля шаблона паспорта (Имя -> Значение по умолчанию)."""
    template = models.ForeignKey(
        PassportTemplate,
        on_delete=models.CASCADE,
        related_name="extra_fields",
        verbose_name="Шаблон",
    )
    name = models.CharField("Наименование", max_length=200)
    default_value = models.TextField("По умолчанию", blank=True, default="")

    class Meta:
        verbose_name = "Дополнительное поле"
        verbose_name_plural = "Дополнительные поля"
        ordering = ["id"]

    def __str__(self):
        return self.name

class DeviceTemplate(TemplateNaming):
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
        through='DeviceTemplateComponent',
        blank=True,
        related_name='device_templates',
        verbose_name="Компоненты в составе",
    )
    subdevices = models.ManyToManyField(
        'self',
        through='DeviceTemplateSubdevice',
        through_fields=('parent', 'subdevice'),
        symmetrical=False,
        blank=True,
        related_name='parent_templates',
        verbose_name="Приборы в составе",
    )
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
        return f"{self.display_name} ({extra})"


class ComponentTemplate(TemplateNaming):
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
        return self.display_name

class DeviceTemplateComponent(models.Model):
    """Связь «прибор — компонент» на уровне шаблонов, с количеством.

    Таблица НЕ создаётся заново: db_table и db_column повторяют старую
    автоматическую M2M-таблицу (passport_manager_devicetemplate_components),
    так что существующие данные сохраняются — миграция 0007 лишь
    добавляет колонку qty.
    """
    device = models.ForeignKey(
        DeviceTemplate,
        on_delete=models.CASCADE,
        related_name='template_component_links',
        db_column='devicetemplate_id',
        verbose_name="Прибор",
    )
    component = models.ForeignKey(
        ComponentTemplate,
        on_delete=models.CASCADE,
        related_name='template_device_links',
        db_column='componenttemplate_id',
        verbose_name="Компонент",
    )
    qty = models.PositiveIntegerField("Количество", default=1)

    class Meta:
        db_table = 'passport_manager_devicetemplate_components'
        verbose_name = "Компонент в составе прибора"
        verbose_name_plural = "Компоненты в составе приборов"
        constraints = [
            models.UniqueConstraint(
                fields=['device', 'component'],
                name='unique_template_component_per_device',
            ),
        ]

    def __str__(self):
        return f"{self.device} ← {self.component} ×{self.qty}"


class DeviceTemplateSubdevice(models.Model):
    """Связь «прибор — прибор» на уровне шаблонов (БЧЭ ← ОИУС), с количеством."""
    parent = models.ForeignKey(
        DeviceTemplate,
        on_delete=models.CASCADE,
        related_name='subdevice_links',
        verbose_name="Прибор",
    )
    subdevice = models.ForeignKey(
        DeviceTemplate,
        on_delete=models.CASCADE,
        related_name='parent_links',
        verbose_name="Входящий прибор",
    )
    qty = models.PositiveIntegerField("Количество", default=1)

    class Meta:
        verbose_name = "Прибор в составе прибора"
        verbose_name_plural = "Приборы в составе приборов"
        constraints = [
            models.UniqueConstraint(
                fields=['parent', 'subdevice'],
                name='unique_template_subdevice_per_device',
            ),
            models.CheckConstraint(
                check=~models.Q(parent=models.F('subdevice')),
                name='template_subdevice_not_self',
            ),
        ]

    def __str__(self):
        return f"{self.parent} ← {self.subdevice} ×{self.qty}"


class PassportAttachment(models.Model):
    """Вложение к шаблону паспорта — внешняя ссылка (чертёж, схема и т.п.)."""

    template = models.ForeignKey(
        PassportTemplate,
        on_delete=models.CASCADE,
        related_name="attachments",
        verbose_name="Шаблон",
    )
    attach_type = models.CharField(
        "Тип",
        max_length=20,
        choices=DOC_TYPE_CHOICES,
        blank=True,
        default="",
    )
    url = models.CharField(
        "Ссылка",
        max_length=1000,
        blank=True,
        default="",
        # CharField, а не URLField: file:// и UNC (\\server\share) URLField не примет
    )
    note = models.TextField("Примечание", blank=True, default="")

    class Meta:
        verbose_name = "Вложение"
        verbose_name_plural = "Вложения"
        ordering = ["id"]

    def __str__(self):
        return f"{self.get_attach_type_display() or '—'}: {self.url[:60]}"
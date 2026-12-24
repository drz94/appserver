"""Модели производства: экземпляры приборов/компонентов, рабочие паспорта и путевой листок."""
from django.db import models
from django import forms
from django.utils import timezone

from staff.models import Employee
from passport_manager.models import ModelChoiceCharField
from production.constants import DEVICE_STATUS_CHOICES
from passport_manager.constants import DOC_TYPE_CHOICES


def _track_status_change(obj):
    """Обновляет status_changed_at при смене статуса (и при создании)."""
    if obj.pk:
        old_status = (
            type(obj).objects.filter(pk=obj.pk)
            .values_list("status", flat=True)
            .first()
        )
        if old_status is not None and old_status != obj.status:
            obj.status_changed_at = timezone.now()
    elif obj.status_changed_at is None:
        obj.status_changed_at = timezone.now()


class ComponentInstance(models.Model):
    template = models.ForeignKey(
        "passport_manager.ComponentTemplate",
        on_delete=models.PROTECT,
        verbose_name="Тип компонента",
    )
    serial_number = models.CharField("Заводской номер", max_length=50)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=DEVICE_STATUS_CHOICES,
        default="in_progress",
    )
    created_at = models.DateTimeField("Дата начала сборки", default=timezone.now)
    updated_at = models.DateTimeField("Дата последнего изменения", default=timezone.now)
    status_changed_at = models.DateTimeField(
        "Дата изменения статуса", null=True, blank=True
    )

    class Meta:
        verbose_name = "Производство: Компонент"
        verbose_name_plural = "Производство: Компоненты"
        unique_together = [("template", "serial_number")]

    def save(self, *args, **kwargs):
        _track_status_change(self)
        super().save(*args, **kwargs)

    def __str__(self):
        name = self.template.display_name
        return f"{name} зав. №{self.serial_number}"

    @property
    def passport_outdated(self) -> bool:
        """Паспорт отстал от шаблона типа: версия или структура операций.

        Производное поле карточки (values.passport_outdated). Считается в
        factory.passport_is_outdated — одном месте на все ручки, чтобы журнал
        приборов и карточка компонента показывали одно и то же.
        """
        from production.services.factory import passport_is_outdated

        passport = self.passports.order_by("-id").first()
        if passport is None:
            return getattr(self.template, "passport_template", None) is not None
        return passport_is_outdated(passport, self)


class DeviceInstance(models.Model):
    template = models.ForeignKey(
        "passport_manager.DeviceTemplate",
        on_delete=models.PROTECT,
        verbose_name="Тип прибора",
    )
    serial_number = models.CharField("Заводской номер", max_length=50)
    status = models.CharField(
        "Статус прибора",
        max_length=20,
        choices=DEVICE_STATUS_CHOICES,
        default="in_progress",
    )
    created_at = models.DateTimeField("Дата начала сборки", default=timezone.now)
    updated_at = models.DateTimeField("Дата последнего изменения", default=timezone.now)
    status_changed_at = models.DateTimeField(
        "Дата изменения статуса", null=True, blank=True
    )
    components = models.ManyToManyField(
        ComponentInstance,
        through="AssemblyHistory",
        through_fields=("device", "component"),
        verbose_name="Установленные компоненты",
        blank=True,
    )
    actual_calibrations = models.JSONField(
        "Расчёты",
        default=dict,
        blank=True,
    )

    class Meta:
        verbose_name = "Производство: Прибор"
        verbose_name_plural = "Производство: Приборы"
        unique_together = [("template", "serial_number")]

    def save(self, *args, **kwargs):
        _track_status_change(self)
        super().save(*args, **kwargs)

    def __str__(self):
        name = self.template.display_name
        return f"{name} зав. №{self.serial_number} [{self.get_status_display()}]"

    @property
    def passport_outdated(self) -> bool:
        """Паспорт отстал от шаблона типа — см. ComponentInstance.passport_outdated."""
        from production.services.factory import passport_is_outdated

        passport = self.passports.order_by("-id").first()
        if passport is None:
            return getattr(self.template, "passport_template", None) is not None
        return passport_is_outdated(passport, self)


class Passport(models.Model):
    """Заполненный паспорт конкретного компонента или прибора."""

    component = models.ForeignKey(
        "production.ComponentInstance",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="passports",
        verbose_name="Компонент",
    )
    device = models.ForeignKey(
        "production.DeviceInstance",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="passports",
        verbose_name="Прибор",
    )
    template = models.ForeignKey(
        "passport_manager.PassportTemplate",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="passports",
        verbose_name="Шаблон",
    )
    template_version = models.PositiveIntegerField("Версия шаблона", default=0)
    title = models.CharField("Заголовок паспорта", max_length=200, blank=True)
    serial_main = models.CharField("Заводской номер изделия", max_length=50, blank=True)
    meta = models.JSONField("Доп. метаданные", default=dict, blank=True)
    updated_at = models.DateTimeField("Дата последнего изменения", auto_now=True)

    class Meta:
        verbose_name = "Паспорт"
        verbose_name_plural = "Паспорт"

    def __str__(self):
        return f"Паспорт для {self.owner}"

    @property
    def owner(self):
        return self.component or self.device or "—"

    @property
    def progress(self):
        total = self.rows.count()
        if total == 0:
            return "0 / 0"
        done = self.rows.filter(is_ok=True).count()
        return f"{done} / {total}"


class PassportRow(models.Model):
    passport = models.ForeignKey(
        Passport,
        on_delete=models.CASCADE,
        related_name="rows",
        verbose_name="Паспорт",
    )
    component = models.ForeignKey(
        "ComponentInstance",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="passport_rows",
    )
    device = models.ForeignKey(
        "DeviceInstance",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="passport_rows",
    )
    order = models.CharField("№ п/п", max_length=10, default="1")
    operation = models.CharField("Наименование операции", max_length=200)
    content = models.CharField("Содержание операции", max_length=500, blank=True)
    norm = models.CharField("По документации", max_length=200, blank=True)
    actual = models.CharField("Фактическое", max_length=200, blank=True)
    is_ok = models.BooleanField("Соответствует норме", default=False)
    responsible_role = ModelChoiceCharField(
        source_model="staff.Employee",
        max_length=20,
        blank=True,
        default="",
        verbose_name="Требуемая роль",
    )
    executor = models.ForeignKey(
        "staff.Employee",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        limit_choices_to={
            "role__in": [
                "assembler_pcb",
                "assembler_mech",
                "assembler_dev",
                "optics",
                "tester",
                "master",
            ]
        },
        verbose_name="Исполнитель",
    )
    executor_date = models.DateField("Дата (исполнитель)", null=True, blank=True)
    btk_required = models.BooleanField("БТК", default=False)
    btk = models.ForeignKey(
        "staff.Employee",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        limit_choices_to={"role": "btk"},
        verbose_name="БТК",
    )
    btk_date = models.DateField("Дата (БТК)", null=True, blank=True)
    btk_actual = models.CharField("Фактическое (БТК)", max_length=200, blank=True)
    btk_is_ok = models.BooleanField("Соответствует (БТК)", default=False)

    class Meta:
        verbose_name = "Строка паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.order}. {self.operation}"


class PassportExtraField(models.Model):
    """Дополнительные поля паспорта (копируются из PassportTemplateExtraField, редактируются в цехе)."""

    passport = models.ForeignKey(
        Passport,
        on_delete=models.CASCADE,
        related_name="extra_fields",
        verbose_name="Паспорт",
    )
    name = models.CharField("Наименование", max_length=200)
    value = models.TextField("Значение", blank=True, default="")

    class Meta:
        verbose_name = "Дополнительное поле паспорта"
        verbose_name_plural = "Дополнительные поля паспорта"
        ordering = ["id"]

    def __str__(self):
        return self.name


class RouteSheetRow(models.Model):
    """Строка путевого листка прибора (свободная история работ, доработок и замен)."""

    device = models.ForeignKey(
        DeviceInstance,
        on_delete=models.CASCADE,
        related_name="route_rows",
        verbose_name="Прибор",
    )
    order = models.PositiveIntegerField("№", default=1)
    operation = models.CharField("Наименование операции", max_length=300)
    note = models.CharField("Отметка о выполнении", max_length=300, blank=True, default="")
    responsible_role = ModelChoiceCharField(
        source_model="staff.Employee",
        max_length=20,
        blank=True,
        default="",
        verbose_name="Должность",
    )
    date = models.DateField("Дата", null=True, blank=True)
    executor = models.ForeignKey(
        "staff.Employee",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="Исполнитель",
    )
    is_done = models.BooleanField("Выполнено", default=False)

    class Meta:
        verbose_name = "Запись путевого листка"
        verbose_name_plural = "Путевой листок"
        ordering = ["order", "id"]

    def __str__(self):
        status = "Выполнено" if self.is_done else "Нет"
        return f"№{self.order} {self.operation} [{status}]"


class AssemblyHistory(models.Model):
    """Связь «прибор — элемент состава»: заполнен ровно один из FK.

    - component — установленный компонент;
    - subdevice — установленный прибор (БЧЭ ← ОИУС).
    """

    STATUS_INSTALLED = "installed"
    STATUS_REMOVED = "removed"
    STATUS_CHOICES = [
        (STATUS_INSTALLED, "Установлен"),
        (STATUS_REMOVED, "Снят"),
    ]

    device = models.ForeignKey(
        DeviceInstance,
        on_delete=models.CASCADE,
        related_name="component_links",
        verbose_name="Прибор",
    )
    component = models.ForeignKey(
        ComponentInstance,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="device_links",
        verbose_name="Компонент",
    )
    subdevice = models.ForeignKey(
        DeviceInstance,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="installed_in_links",
        verbose_name="Входящий прибор",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_INSTALLED,
    )
    updated_at = models.DateField("Дата", auto_now=True)

    class Meta:
        verbose_name = "Часть состава прибора"
        verbose_name_plural = "Состав приборов"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(component__isnull=False, subdevice__isnull=True)
                    | models.Q(component__isnull=True, subdevice__isnull=False)
                ),
                name="assembly_link_component_xor_subdevice",
            ),
            models.UniqueConstraint(
                fields=["device", "component", "status"],
                condition=models.Q(component__isnull=False),
                name="assembly_unique_device_component_status",
            ),
            models.UniqueConstraint(
                fields=["device", "subdevice", "status"],
                condition=models.Q(subdevice__isnull=False),
                name="assembly_unique_device_subdevice_status",
            ),
        ]

    def __str__(self):
        item = self.component or self.subdevice
        return f"{self.device} ← {item} [{self.get_status_display()}]"


class DeviceDocument(models.Model):
    """Дополнительный документ изделия (прибора ИЛИ компонента)."""

    device = models.ForeignKey(
        DeviceInstance, null=True, blank=True,
        on_delete=models.CASCADE, related_name="documents",
        verbose_name="Прибор",
    )
    component = models.ForeignKey(
        ComponentInstance, null=True, blank=True,
        on_delete=models.CASCADE, related_name="documents",
        verbose_name="Компонент",
    )
    attach_type = models.CharField("Тип", max_length=20, choices=DOC_TYPE_CHOICES, blank=True, default="")
    url = models.CharField("Ссылка", max_length=1000, blank=True, default="")
    note = models.TextField("Примечание", blank=True, default="")

    class Meta:
        verbose_name = "Дополнительный документ"
        verbose_name_plural = "Дополнительные документы"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(device__isnull=False, component__isnull=True)
                    | models.Q(device__isnull=True, component__isnull=False)
                ),
                name="document_device_xor_component",
            ),
        ]

    def __str__(self):
        return f"{self.get_attach_type_display() or '—'}: {self.url[:60]}"
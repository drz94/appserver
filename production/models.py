from django.db import models

STATUS_CHOICES = [
    ('in_progress', 'В процессе сборки'),
    ('completed', 'Сдан'),
    ('broken', 'Неисправность'),
]
class ComponentInstance(models.Model):
    """
    Реальная составная часть прибора
    Создаёт: Цех
    Связи: FK -> ComponentTemplate;
           OneToMany <- Passport (related_name='passports').
    """
    template = models.ForeignKey(
        'passport_manager.ComponentTemplate',
        on_delete=models.PROTECT,
        verbose_name="Тип компонента",
    )
    serial_number = models.CharField("Заводской номер", max_length=50)
    status = models.CharField(
        "Текущий статус", max_length=20,
        choices=STATUS_CHOICES, default='in_progress'
    )
    created_at = models.DateTimeField("Дата начала сборки", auto_now_add=True)
    updated_at = models.DateTimeField("Дата последнего изменения", auto_now=True)

    class Meta:
        verbose_name = "Производство: Компонент"
        verbose_name_plural = "Производство: Компоненты"
        unique_together = [("template", "serial_number")]

    def __str__(self):
        return f"{self.template.name} зав. №{self.serial_number}"

      
class DeviceInstance(models.Model):
    """
    Реальный прибор. состоящий из компонентов
    Создаёт: Цех
    Связи: FK -> DeviceTemplate;
           M2M -> ComponentInstance
           OneToMany <- Passport (related_name='passports').
    """

    template = models.ForeignKey('passport_manager.DeviceTemplate', on_delete=models.PROTECT, verbose_name="Тип")
    serial_number = models.CharField("Заводской (серийный) номер", max_length=50, unique=True)
    status = models.CharField("Текущий статус прибора", max_length=20, choices=STATUS_CHOICES, default='in_progress')
    created_at = models.DateTimeField("Дата начала сборки", auto_now_add=True)
    updated_at = models.DateTimeField("Дата последнего изменения", auto_now=True)
    components = models.ManyToManyField(ComponentInstance, verbose_name="Установленные компоненты", blank=True)
    actual_calibrations = models.JSONField("расчёты", default=dict, blank=True) # данные для расчёта акутроником

    class Meta:
        verbose_name = "Производство: Прибор"
        verbose_name_plural = "Производство: Приборы"
        unique_together = [("template", "serial_number")]

    def __str__(self):
        return f"{self.template.device_key} зав. №{self.serial_number} [{self.get_status_display()}]"


class Passport(models.Model):
    """
    Заполненный паспорт конкретного компонента или прибора
    Создаётся автоматически из PassportTemplate при создании ComponentInstance/DeviceInstance.
    Создаёт: сигнал
    Связи: FK -> ComponentInstance / DeviceInstance;
           OneToMany -> PassportRow.
    """
    component = models.ForeignKey(
        'production.ComponentInstance',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='passports',
    )
    device = models.ForeignKey(
        'production.DeviceInstance',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='passports',
    )

    template = models.ForeignKey(
        'passport_manager.PassportTemplate',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='passports',
        verbose_name="Из какого шаблона создан",
    )

    title       = models.CharField("Заголовок паспорта", max_length=200, blank=True)
    serial_main = models.CharField("Заводской номер изделия", max_length=50, blank=True)
    meta        = models.JSONField("Доп. метаданные", default=dict, blank=True)
    is_ready = models.BooleanField("Готов к работе", default=False)

    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Изменён", auto_now=True)

    class Meta:
        verbose_name = "Паспорт"
        verbose_name_plural = "Паспорта"

    def __str__(self):
        who = self.component or self.device or "—"
        return f"Паспорт для {who}"
    @property
    def progress(self):
        total = self.rows.count()
        if total == 0:
            return "0 / 0"
        done = self.rows.exclude(actual='').count()
        return f"{done} / {total}"

class PassportRow(models.Model):
    """
    заполненная строка из template + поля с исполнителями
    Создаёт: сигнал
    Связи: FK -> Passport.
    """
    passport = models.ForeignKey(
        Passport,
        on_delete=models.CASCADE,
        related_name='rows',
    )
    component = models.ForeignKey(
        'ComponentInstance',
        null=True, blank=True,
        on_delete=models.CASCADE,
        related_name='passport_rows',
    )
    device = models.ForeignKey(
        'DeviceInstance',
        null=True, blank=True,
        on_delete=models.CASCADE,
        related_name='passport_rows',
    )
    order     = models.PositiveIntegerField("№ п/п", default=1)
    operation = models.CharField("Наименование операции", max_length=200)
    content   = models.TextField("Содержание операции", blank=True)
    norm      = models.CharField("По документации", max_length=200, blank=True)
    actual    = models.CharField("Фактическое", max_length=200, blank=True)

    executor_name = models.CharField("ФИО исполнителя", max_length=200, blank=True)
    executor_date = models.DateField("Дата исполнителя", null=True, blank=True)
    btk_name      = models.CharField("ФИО БТК", max_length=200, blank=True)
    btk_date      = models.DateField("Дата БТК", null=True, blank=True)

    class Meta:
        verbose_name = "Строка паспорта"
        verbose_name_plural = "Строки паспорта"
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.order}. {self.operation} — {self.content[:40]}"
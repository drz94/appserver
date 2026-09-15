from django.db import models

STATUS_CHOICES = [
    ('in_progress', 'В процессе сборки'),
    ('completed', 'Сдан'),
    ('broken', 'Неисправность'),
]
class ComponentInstance(models.Model):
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
        verbose_name = "Компонент в производстве"
        verbose_name_plural = "Компоненты в производстве"
        unique_together = [("template", "serial_number")]

    def __str__(self):
        return f"{self.template.name} зав. №{self.serial_number}"

      
class DeviceInstance(models.Model):


    # Ссылка на шаблон: прибор №123 знает, какова его базовая структура
    template = models.ForeignKey('passport_manager.DeviceTemplate', on_delete=models.PROTECT, verbose_name="Шаблон (Модель)")
    serial_number = models.CharField("Заводской (серийный) номер", max_length=50, unique=True)
    status = models.CharField("Текущий статус прибора", max_length=20, choices=STATUS_CHOICES, default='in_progress')
    created_at = models.DateTimeField("Дата начала сборки", auto_now_add=True)
    updated_at = models.DateTimeField("Дата последнего изменения", auto_now=True)
    # Связь с конкретными платами и оптикой, установленными внутрь этой коробки
    components = models.ManyToManyField(ComponentInstance, verbose_name="Установленные компоненты", blank=True)
    # Сюда расчетные утилиты запишут фактические МК, вычисленные стендом именно для этой железки
    actual_calibrations = models.JSONField("Фактические результаты расчетов стенда", default=dict, blank=True)

    class Meta:
        verbose_name = "Прибор в производстве"
        verbose_name_plural = "Приборы в производстве"
        unique_together = [("template", "serial_number")]

    def __str__(self):
        return f"{self.template.device_key} зав. №{self.serial_number} [{self.get_status_display()}]"
from django.db import models

class DeviceTemplate(models.Model):
    """
    ЕДИНЫЙ ШАБЛОН ИЗДЕЛИЯ (Спецификация)
    Сюда одновременно смотрят и КБ, и Технологи.
    """
    device_key = models.CharField("Ключ прибора", max_length=100, unique=True)
    name = models.CharField("Сокращенное имя (н-р, ОИУС501)", max_length=100, blank=True)
    name_full = models.CharField("Полное наименование (Децимальный номер)", max_length=100, blank=True)
    device_type = models.CharField("Тип прибора (Одноосники, БЧЭ)", max_length=50, blank=True)
    components_spec = models.JSONField("Спецификация компонентов", default=dict, blank=True)
    settings = models.JSONField("Данные конфигурации КБ", default=dict, blank=True)

    class Meta:
        verbose_name = "Шаблон изделия"
        verbose_name_plural = "Шаблоны изделий"

    def __str__(self):
        return f"{self.device_key} ({self.name or 'Новый шаблон'})"


class ComponentInstance(models.Model):
    """
    РЕАЛЬНЫЙ ФИЗИЧЕСКИЙ БЛОК В ЦЕХУ
    Конкретный МИОМ или БЦО со своим заводским номером.
    """
    CATEGORY_CHOICES = [
        ('optics', 'Оптика'),
        ('units', 'Сборочные единицы')
    ]
    category = models.CharField("Категория", max_length=20, choices=CATEGORY_CHOICES)
    type_name = models.CharField("Тип узла (н-р, МИОМ, БЦО)", max_length=50)
    serial_number = models.CharField("Заводской номер компонента", max_length=50, unique=True)
    passport_data = models.JSONField("Данные паспорта блока", default=dict, blank=True)

    class Meta:
        verbose_name = "Физический компонент"
        verbose_name_plural = "Физические компоненты"

    def __str__(self):
        return f"{self.type_name} зав. №{self.serial_number}"


class ProductionDevice(models.Model):
    """
    РЕАЛЬНЫЙ ПРИБОР НА ПРОИЗВОДСТВЕННОЙ ЛИНИИ
    Конкретное изделие с заводским номером, которое собирают в цеху по шаблону.
    """
    STATUS_CHOICES = [
        ('in_progress', 'В процессе сборки'),
        ('completed', 'Сдан'),
        ('broken', 'Неисправность'),
    ]

    # Ссылка на шаблон: прибор №123 знает, какова его базовая структура
    template = models.ForeignKey(DeviceTemplate, on_delete=models.PROTECT, verbose_name="Шаблон (Модель)")
    serial_number = models.CharField("Заводской (серийный) номер", max_length=50, unique=True)
    status = models.CharField("Текущий статус прибора", max_length=20, choices=STATUS_CHOICES, default='in_progress')
    created_at = models.DateTimeField("Дата начала сборки", auto_now_add=True)
    updated_at = models.DateTimeField("Дата последнего изменения", auto_now=True)

    # Связь с конкретными платами и оптикой, установленными внутрь этой коробки
    components = models.ManyToManyField(ComponentInstance, verbose_name="Установленные компоненты", blank=True)

    # Сюда расчетные утилиты запишут фактические МК, вычисленные стендом именно для этой железки
    actual_calibrations = models.JSONField("Фактические результаты расчетов стенда", default=dict, blank=True)

    class Meta:
        verbose_name = "Прибор на производстве"
        verbose_name_plural = "Приборы на производстве"

    def __str__(self):
        return f"{self.template.device_key} зав. №{self.serial_number} [{self.get_status_display()}]"
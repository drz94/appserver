"""Константы и справочники статусов для модуля производства."""

DEVICE_STATUS_CHOICES = [
    ("in_progress", "В процессе сборки"),
    ("completed", "Изготовлен"),
    ("stored", "Сдан"),
    ("broken", "Неисправность"),
]

ROUTE_STATUS_CHOICES = [
    (False, "Нет"),
    (True, "Выполнено"),
]
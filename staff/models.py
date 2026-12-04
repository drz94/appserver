#staff/models.py
from django.db import models

class Employee(models.Model):
    ROLE_CHOICES = [
        ('technologist', 'Технолог'),
        ('kitter', 'Комплектовщик'),
        ('assembler_pcb', 'Монтажник плат'),
        ('assembler_mech', 'Сборщик'),
        ('assembler_dev', 'Монтажник приборов'),
        ('tester', 'Регулировщик'),
        ('optics', 'Оптик'),
        ('btk', 'БТК'),
        ('engineer', 'Инженер'),
        ('master', 'Начальник'),
    ]

    full_name = models.CharField("ФИО", max_length=200)
    role      = models.CharField("Роль", max_length=20, choices=ROLE_CHOICES)

    class Meta:
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"

    def __str__(self):
        return self.full_name

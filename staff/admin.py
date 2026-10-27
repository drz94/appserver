from django.contrib import admin
from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display  = ('full_name', 'role')
    list_filter   = ('role',)
    search_fields = ('full_name',)
from django.contrib import admin
from .models import Passport, DeviceTemplate, ComponentTemplate


from django.contrib import admin
from .models import Passport, PassportRow, DeviceTemplate, ComponentTemplate


class PassportRowInline(admin.TabularInline):
    """Строки паспорта редактируются прямо внутри формы паспорта."""
    model = PassportRow
    extra = 1                             # сколько пустых строк показывать сразу
    fields = (
        'order', 'operation', 'content',
        'norm', 'actual',
        'executor_name', 'executor_date',
        'btk_name', 'btk_date',
    )
    ordering = ('order', 'id')


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ('id', 'component', 'device', 'serial_main', 'created_at')
    search_fields = ('serial_main',)
    inlines = [PassportRowInline]          # ← вот тут подключаем


@admin.register(DeviceTemplate)
class DeviceTemplateAdmin(admin.ModelAdmin):
    list_display  = ('device_key', 'name', 'device_type')
    search_fields = ('device_key', 'name')


@admin.register(ComponentTemplate)
class ComponentTemplateAdmin(admin.ModelAdmin):
    list_display  = ('name', 'name_full', 'category')
    list_filter   = ('category',)
    search_fields = ('name', 'name_full')
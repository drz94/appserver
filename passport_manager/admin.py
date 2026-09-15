from django.contrib import admin
from .models import Passport, DeviceTemplate, ComponentTemplate


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ('id', 'component', 'device', 'created_at')


@admin.register(DeviceTemplate)
class DeviceTemplateAdmin(admin.ModelAdmin):
    list_display  = ('device_key', 'name', 'device_type')
    search_fields = ('device_key', 'name')


@admin.register(ComponentTemplate)
class ComponentTemplateAdmin(admin.ModelAdmin):
    list_display  = ('name', 'name_full', 'category')
    list_filter   = ('category',)
    search_fields = ('name', 'name_full')
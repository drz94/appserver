from django.contrib import admin
from .models import ComponentInstance, DeviceInstance



@admin.register(ComponentInstance)
class ComponentInstanceAdmin(admin.ModelAdmin):
    ordering = ('-updated_at',)
    list_display  = ('template', 'serial_number', 'status', 'created_at', 'updated_at')
    list_filter   = ('status', 'template__category')
    search_fields = ('serial_number', 'template__name')


@admin.register(DeviceInstance)
class DeviceInstanceAdmin(admin.ModelAdmin):
    ordering = ('-updated_at',)
    list_display  = ('template', 'serial_number', 'status', 'created_at', 'updated_at')
    list_filter   = ('status', 'template__device_type')
    search_fields = ('serial_number', 'template__device_key')
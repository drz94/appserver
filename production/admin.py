from django.contrib import admin

from django.contrib import admin
from .models import ComponentInstance, ProductionDevice, DeviceTemplate

admin.site.register(ComponentInstance)
admin.site.register(ProductionDevice)
admin.site.register(DeviceTemplate)


# @admin.register(Device)
# class DeviceAdmin(admin.ModelAdmin):
#     list_display = ('id', 'name', 'type_name') 
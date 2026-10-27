from django.contrib import admin
from .models import (
    DeviceTemplate,
    ComponentTemplate,
    PassportTemplate,
    PassportTemplateRow,
)


class PassportTemplateRowInline(admin.TabularInline):
    model = PassportTemplateRow
    extra = 0
    fields = ('order', 'operation', 'content', 'norm')
    ordering = ('order', 'id')


@admin.register(DeviceTemplate)
class DeviceTemplateAdmin(admin.ModelAdmin):
    list_display      = ('device_key', 'name', 'device_type')
    search_fields     = ('device_key', 'name')
    filter_horizontal = ('components',)


@admin.register(ComponentTemplate)
class ComponentTemplateAdmin(admin.ModelAdmin):
    list_display  = ('name', 'name_full', 'category')
    list_filter   = ('category',)
    search_fields = ('name', 'name_full')


@admin.register(PassportTemplate)
class PassportTemplateAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'title', 'component_template', 'device_template',
        'version', 'rows_count'
    )
    search_fields = ('title',)
    inlines = [PassportTemplateRowInline]

    def rows_count(self, obj):
        return obj.rows.count()
    rows_count.short_description = "Строк"
from django.contrib import admin
from .models import ComponentInstance, DeviceInstance, Passport, PassportRow


class PassportRowInline(admin.TabularInline):
    model = PassportRow
    extra = 0
    fields = (
        'order', 'operation', 'content', 'norm', 'actual',
        'executor_name', 'executor_date', 'btk_name', 'btk_date',
    )
    ordering = ('order', 'id')


class PassportInline(admin.StackedInline):
    """
    Паспорт — показывается внутри карточки компонента/прибора.
    show_change_link=True даёт ссылку 'открыть отдельно' — там таблица строк.
    """
    model = Passport
    extra = 0
    max_num = 1
    can_delete = False
    fields = ('title', 'serial_main',)
    readonly_fields = ('title', 'serial_main',)
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        if obj is None:
            return False
        return True

    def progress_display(self, obj):
        return obj.progress

    progress_display.short_description = "Прогресс"


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'component', 'device', 'serial_main', 'created_at')
    search_fields = ('serial_main', 'title')
    inlines = [PassportRowInline]


# --- Компонент с inline паспорта ---
@admin.register(ComponentInstance)
class ComponentInstanceAdmin(admin.ModelAdmin):
    list_display = ('template', 'serial_number', 'status', 'created_at')
    list_filter = ('status', 'template__category')
    search_fields = ('serial_number', 'template__name')
    inlines = [PassportInline, PassportRowInline]


# --- Прибор с inline паспорта ---
@admin.register(DeviceInstance)
class DeviceInstanceAdmin(admin.ModelAdmin):
    list_display = ('template', 'serial_number', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('serial_number',)
    filter_horizontal = ('components',)
    inlines = [PassportInline, PassportRowInline]

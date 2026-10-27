from django.contrib import admin
from .models import ComponentInstance, DeviceInstance, Passport, PassportRow


class PassportRowInline(admin.TabularInline):
    model = PassportRow
    extra = 0
    can_delete = False
    fields = (
        'order', 'operation', 'content', 'norm', 'actual', 'is_ok',
        'executor', 'executor_date', 'btk', 'btk_date',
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
    fields = ('title', 'serial_main', 'progress_display', 'updated_at')
    readonly_fields = ('title', 'serial_main', 'template_version', 'progress_display', 'updated_at')
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False #edited by signal

    def progress_display(self, obj):
        return obj.progress
    progress_display.short_description = "Прогресс"


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ('id', 'owner', 'serial_main', 'progress', 'updated_at')
    search_fields = ('serial_main', 'title')
    inlines       = [PassportRowInline]
    fields = (
        'component', 'device',
        'serial_main',
        'template', 'meta',
        'updated_at',
    )
    readonly_fields = (
        'component', 'device',
        'serial_main',
        'template',
        'updated_at',
    )

    def has_add_permission(self, request):
        return False        # ← запретить создание вручную


# --- Компонент с inline паспорта ---
@admin.register(ComponentInstance)
class ComponentInstanceAdmin(admin.ModelAdmin):
    list_display = ('template', 'serial_number', 'status', 'passport_progress', 'created_at')
    list_filter = ('status', 'template__category')
    search_fields = ('serial_number', 'template__name')
    def get_inlines(self, request, obj):
        if obj is None:
            return []
        return [PassportInline, PassportRowInline]
    def passport_progress(self, obj):
        p = obj.passports.first()
        return p.progress if p else "—"
    passport_progress.short_description = "Выполнено операций"


# --- Прибор с inline паспорта ---
@admin.register(DeviceInstance)
class DeviceInstanceAdmin(admin.ModelAdmin):
    list_display = ('template', 'serial_number', 'status', 'passport_progress', 'created_at')
    list_filter = ('status',)
    search_fields = ('serial_number',)
    filter_horizontal = ('components',)
    def get_inlines(self, request, obj):
        if obj is None:
            return []
        return [PassportInline, PassportRowInline]
    def passport_progress(self, obj):
        p = obj.passports.first()
        return p.progress if p else "—"
    passport_progress.short_description = "Выполнено операций"


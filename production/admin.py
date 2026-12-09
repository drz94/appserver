from django import forms
from django.contrib import admin
from production.services.sources import _employees_qs as get_employees_queryset

from production.models import (
    AssemblyHistory,
    ComponentInstance,
    DeviceInstance,
    Passport,
    PassportExtraField,
    PassportRow,
    RouteSheetRow,
    DeviceDocument,
)
from staff.models import Employee


class PassportRowForm(forms.ModelForm):
    class Meta:
        model = PassportRow
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        role = getattr(self.instance, "responsible_role", None)
        if role and "executor" in self.fields:
            self.fields["executor"].queryset = get_employees_queryset(role)


class PassportRowInline(admin.TabularInline):
    model = PassportRow
    form = PassportRowForm
    extra = 0
    can_delete = False
    fields = (
        "order",
        "operation",
        "content",
        "norm",
        "actual",
        "is_ok",
        "responsible_role",
        "executor",
        "executor_date",
        "btk",
        "btk_date",
    )
    readonly_fields = ("order", "operation", "content", "norm", "responsible_role")
    ordering = ("order", "id")
    
class AssemblyHistoryInline(admin.TabularInline):
    """Состав прибора: установленные компоненты и входящие приборы."""

    model = AssemblyHistory
    fk_name = "device"
    extra = 0
    fields = ("component", "subdevice", "status", "updated_at")
    readonly_fields = ("updated_at",)


class ComponentMembershipInline(admin.TabularInline):
    """Приборы, в состав которых входит данный компонент."""

    model = AssemblyHistory
    fk_name = "component"
    extra = 0
    fields = ("device", "status", "updated_at")
    readonly_fields = ("updated_at",)
    verbose_name = "Входит в состав прибора"
    verbose_name_plural = "Входит в состав приборов"


class SubdeviceMembershipInline(admin.TabularInline):
    """Приборы, в состав которых входит данный прибор."""

    model = AssemblyHistory
    fk_name = "subdevice"
    extra = 0
    fields = ("device", "status", "updated_at")
    readonly_fields = ("updated_at",)
    verbose_name = "Входит в состав прибора"
    verbose_name_plural = "Входит в состав приборов"

class PassportExtraFieldInline(admin.TabularInline):
    model = PassportExtraField
    extra = 0
    fields = ("name", "value")
class DeviceDocumentInline(admin.TabularInline):
    model = DeviceDocument
    fk_name = "device"
    extra = 0
    fields = ("attach_type", "url", "note")

class ComponentDocumentInline(admin.TabularInline):
    model = DeviceDocument
    fk_name = "component"
    extra = 0
    fields = ("attach_type", "url", "note")

class RouteSheetRowInline(admin.TabularInline):
    """Путевой листок внутри карточки прибора."""

    model = RouteSheetRow
    extra = 0
    fields = ("order", "operation", "note", "executor", "date", "is_done")
    ordering = ("order", "id")


class PassportInline(admin.StackedInline):
    """Сводка паспорта внутри карточки компонента/прибора."""

    model = Passport
    extra = 0
    max_num = 1
    can_delete = False
    fields = ("title", "serial_main", "template_version", "progress_display", "updated_at")
    readonly_fields = ("title", "serial_main", "template_version", "progress_display", "updated_at")

    def has_add_permission(self, request, obj=None):
        return False

    def progress_display(self, obj):
        return obj.progress
    progress_display.short_description = "Прогресс"


@admin.register(ComponentInstance)
class ComponentInstanceAdmin(admin.ModelAdmin):
    list_display = ("template", "serial_number", "status", "passport_progress", "created_at")
    list_filter = ("status", "template__category")
    search_fields = ("serial_number", "template__short_name", "template__designation")

    def get_inlines(self, request, obj):
        if obj is None:
            return []
        return [PassportInline, PassportRowInline, ComponentMembershipInline, ComponentDocumentInline]

    def passport_progress(self, obj):
        p = obj.passports.first()
        return p.progress if p else "-"
    passport_progress.short_description = "Выполнено операций"


@admin.register(DeviceInstance)
class DeviceInstanceAdmin(admin.ModelAdmin):
    list_display = ("template", "serial_number", "status", "passport_progress", "created_at")
    list_filter = ("status", "template__category")
    search_fields = ("serial_number", "template__short_name", "template__designation")

    def get_inlines(self, request, obj):
        if obj is None:
            return []
        return [PassportInline, RouteSheetRowInline, PassportRowInline,
                AssemblyHistoryInline, SubdeviceMembershipInline, DeviceDocumentInline]

    def passport_progress(self, obj):
        p = obj.passports.first()
        return p.progress if p else "-"
    passport_progress.short_description = "Выполнено операций"
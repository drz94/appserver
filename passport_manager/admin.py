from django import forms
from django.contrib import admin
from django.db import transaction

from .models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
    PassportAttachment,
    PassportTemplate,
    PassportTemplateExtraField,
    PassportTemplateRow,
)
from .services.passport_service import clone_passport_data
from .services.sources import invalidate_sources_cache


# =====================================================================
# 1. Инлайны таблиц, привязанные к obj.passport_template
# =====================================================================

class PassportChildInline(admin.TabularInline):
    """Позволяет редактировать дочерние таблицы PassportTemplate прямо внутри прибора/компонента."""
    extra = 0

    def __init__(self, parent_model, admin_site):
        # Подменяем родительскую модель на PassportTemplate, так как FK таблиц ссылается на него
        super().__init__(PassportTemplate, admin_site)

    def get_formset(self, request, obj=None, **kwargs):
        BaseFormSet = super().get_formset(request, obj, **kwargs)

        class PassportBoundFormSet(BaseFormSet):
            def __init__(self, *args, **fs_kwargs):
                parent = fs_kwargs.get("instance")
                if parent is not None and not isinstance(parent, PassportTemplate):
                    fs_kwargs["instance"] = getattr(parent, "passport_template", None) or PassportTemplate()
                super().__init__(*args, **fs_kwargs)

        return PassportBoundFormSet


class PassportTemplateRowInline(PassportChildInline):
    model = PassportTemplateRow
    fields = ("order", "operation", "content", "norm", "responsible_role")
    ordering = ("order", "id")


class PassportTemplateExtraFieldInline(PassportChildInline):
    model = PassportTemplateExtraField
    fields = ("name", "default_value")
    ordering = ("id",)


class PassportAttachmentInline(PassportChildInline):
    model = PassportAttachment
    fields = ("attach_type", "url", "note")
    ordering = ("id",)


class DeviceTemplateComponentInline(admin.TabularInline):
    """Компоненты в составе прибора (с количеством)."""
    model = DeviceTemplateComponent
    fk_name = "device"
    extra = 0
    autocomplete_fields = ("component",)


class DeviceTemplateSubdeviceInline(admin.TabularInline):
    """Приборы в составе прибора (БЧЭ ← ОИУС), с количеством."""
    model = DeviceTemplateSubdevice
    fk_name = "parent"
    extra = 0
    autocomplete_fields = ("subdevice",)


# =====================================================================
# 2. Единая форма прибора/компонента + поля паспорта + "Наследовать из"
# =====================================================================

class BaseEntityPassportForm(forms.ModelForm):
    copy_from = forms.ModelChoiceField(
        queryset=None,
        required=False,
        label="Наследовать из",
        help_text="Выберите прототип, чтобы скопировать его паспорт, таблицы и связи.",
    )

    # Поля самого PassportTemplate, вынесенные на форму изделия
    version = PassportTemplate._meta.get_field("version").formfield(initial=1)
    created_by = PassportTemplate._meta.get_field("created_by").formfield()
    created_at = PassportTemplate._meta.get_field("created_at").formfield(
        widget=admin.widgets.AdminDateWidget()
    )
    updated_by = PassportTemplate._meta.get_field("updated_by").formfield()
    updated_at = PassportTemplate._meta.get_field("updated_at").formfield(
        widget=admin.widgets.AdminDateWidget()
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        model_cls = self._meta.model
        qs = model_cls.objects.filter(passport_template__isnull=False).order_by("short_name", "designation")
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["copy_from"].queryset = qs

        # Заполняем поля паспорта при открытии существующего изделия
        tpl = getattr(self.instance, "passport_template", None) if self.instance and self.instance.pk else None
        if tpl:
            self.initial["version"] = tpl.version
            self.initial["created_by"] = tpl.created_by_id
            self.initial["created_at"] = tpl.created_at
            self.initial["updated_by"] = tpl.updated_by_id
            self.initial["updated_at"] = tpl.updated_at


class DeviceTemplateAdminForm(BaseEntityPassportForm):
    class Meta:
        model = DeviceTemplate
        exclude = ("passport_template",)


class ComponentTemplateAdminForm(BaseEntityPassportForm):
    class Meta:
        model = ComponentTemplate
        exclude = ("passport_template",)


# =====================================================================
# 3. Админки приборов и компонентов
# =====================================================================

class BaseEntityPassportAdmin(admin.ModelAdmin):
    list_filter = ("category", "subcategory")
    inlines = [
        PassportTemplateRowInline,
        PassportTemplateExtraFieldInline,
        PassportAttachmentInline,
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("passport_template")

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        tpl = obj.passport_template or PassportTemplate()
        tpl.version = form.cleaned_data.get("version") or 1
        tpl.created_by = form.cleaned_data.get("created_by")
        tpl.created_at = form.cleaned_data.get("created_at")
        tpl.updated_by = form.cleaned_data.get("updated_by")
        tpl.updated_at = form.cleaned_data.get("updated_at")
        tpl.save()

        if obj.passport_template_id != tpl.id:
            obj.passport_template = tpl
            obj.save(update_fields=["passport_template"])

        invalidate_sources_cache()

    def save_related(self, request, form, formsets, change):
        # 1. Всегда вызываем super — он создаст new_objects/changed_objects/deleted_objects
        super().save_related(request, form, formsets, change)

        # 2. Если выбрано "Наследовать из" — заменяем данные паспорта скопированными
        copy_from = form.cleaned_data.get("copy_from")
        if copy_from:
            tpl = form.instance.passport_template
            clone_passport_data(copy_from, form.instance, tpl)
            invalidate_sources_cache()

    def delete_model(self, request, obj):
        tpl = obj.passport_template
        super().delete_model(request, obj)
        if tpl:
            tpl.delete()
        invalidate_sources_cache()


@admin.register(DeviceTemplate)
class DeviceTemplateAdmin(BaseEntityPassportAdmin):
    form = DeviceTemplateAdminForm
    list_display = ("designation", "short_name", "denotation", "category", "subcategory")
    search_fields = ("designation", "short_name", "denotation")
    inlines = BaseEntityPassportAdmin.inlines + [
        DeviceTemplateComponentInline,
        DeviceTemplateSubdeviceInline,
    ]

    fieldsets = (
        ("Основное", {
            "fields": ("category", "subcategory", "denotation", "designation", "short_name", "copy_from"),
        }),
        ("Паспорт", {
            "fields": ("version", ("created_by", "created_at"), ("updated_by", "updated_at")),
        }),
    )


@admin.register(ComponentTemplate)
class ComponentTemplateAdmin(BaseEntityPassportAdmin):
    form = ComponentTemplateAdminForm
    list_display = ("designation", "short_name", "subcategory", "category")
    search_fields = ("designation", "short_name")

    fieldsets = (
        ("Основное", {
            "fields": ("category", "subcategory", "designation", "short_name", "copy_from"),
        }),
        ("Паспорт", {
            "fields": ("version", ("created_by", "created_at"), ("updated_by", "updated_at")),
        }),
    )
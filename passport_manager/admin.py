# passport_manager/admin.py
from django import forms
from django.contrib import admin
from django.db import transaction
from django.db.models import Q

from .models import (
    ComponentTemplate,
    DeviceTemplate,
    PassportTemplate,
    PassportTemplateRow,
    PassportTemplateExtraField,
    PassportAttachment,
)

from .constants import (
    DEVICE_SUBCATEGORY_CHOICES,
    COMPONENT_SUBCATEGORY_CHOICES,
)
class PassportTemplateRowInline(admin.TabularInline):
    model = PassportTemplateRow
    extra = 0
    fields = ('order', 'operation', 'content', 'norm', 'responsible_role')
    ordering = ('order', 'id')


@admin.register(DeviceTemplate)
class DeviceTemplateAdmin(admin.ModelAdmin):
    list_display      = ('designation', 'short_name', 'denotation', 'category','subcategory')
    list_filter       = ('category','subcategory')
    search_fields     = ('designation', 'short_name', 'denotation')
    filter_horizontal = ('components',)


@admin.register(ComponentTemplate)
class ComponentTemplateAdmin(admin.ModelAdmin):
    list_display  = ('designation', 'short_name', 'subcategory', 'category')
    list_filter   = ('category', 'subcategory')
    search_fields = ('designation', 'short_name')

    
class PassportTemplateExtraFieldInline(admin.TabularInline):
    model = PassportTemplateExtraField
    extra = 0
    fields = ("name", "default_value")

class PassportAttachmentInline(admin.TabularInline):
    model = PassportAttachment
    extra = 0
    fields = ("attach_type", "url", "note")
    ordering = ("id",)    
    
class PassportTemplateForm(forms.ModelForm):
    """Форма с одним объединённым списком приборов и компонентов."""
    owner_target = forms.ChoiceField(
        required=False,
        label="Паспорт для:",
        help_text=(
            "изделия с паспортами скрыты"
        ),
    )

    class Meta:
        model = PassportTemplate
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        devices = DeviceTemplate.objects.filter(
            Q(passport_template__isnull=True) | Q(passport_template=self.instance)
        ).order_by('designation')

        components = ComponentTemplate.objects.filter(
            Q(passport_template__isnull=True) | Q(passport_template=self.instance)
        ).order_by('designation')

        choices = [('', '— выберите изделие —')]

        choices.extend([
            (
                f"device_{d.id}",
                f"[Прибор] {d.short_name or d.designation}"
                f"{f' ({d.denotation})' if d.denotation else ''}",
            )
            for d in devices
        ])
        choices.extend([
            (
                f"component_{c.id}",
                f"[Компонент] {c.short_name or c.designation}"
                f"{f' ({c.designation})' if c.short_name else ''}",
            )
            for c in components
        ])

        self.fields['owner_target'].choices = choices

        if self.instance and self.instance.pk:
            if hasattr(self.instance, 'device_template') and self.instance.device_template:
                self.initial['owner_target'] = f"device_{self.instance.device_template.id}"
            elif hasattr(self.instance, 'component_template') and self.instance.component_template:
                self.initial['owner_target'] = f"component_{self.instance.component_template.id}"

class OwnerTypeFilter(admin.SimpleListFilter):
    title = "Тип изделия"
    parameter_name = "owner_type"

    def lookups(self, request, model_admin):
        return (('device', 'Прибор'), ('component', 'Компонент'))

    def queryset(self, request, queryset):
        if self.value() == 'device':
            return queryset.filter(device_template__isnull=False)
        if self.value() == 'component':
            return queryset.filter(component_template__isnull=False)
        return queryset


class OwnerSubcategoryFilter(admin.SimpleListFilter):
    title = "Подкатегория"
    parameter_name = "subcategory"

    def lookups(self, request, model_admin):
        owner_type = request.GET.get('owner_type')
        if owner_type == 'device':
            return list(DEVICE_SUBCATEGORY_CHOICES)
        if owner_type == 'component':
            return list(COMPONENT_SUBCATEGORY_CHOICES)
        # тип не выбран — фильтр пустой (только «Все»)
        return []

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        return queryset.filter(
            Q(device_template__subcategory=value) |
            Q(component_template__subcategory=value)
        )


@admin.register(PassportTemplate)
class PassportTemplateAdmin(admin.ModelAdmin):
    form = PassportTemplateForm
    list_display = ('id', 'get_owner_name', 'version')
    list_filter = (OwnerTypeFilter, OwnerSubcategoryFilter)
    inlines = [PassportTemplateRowInline, PassportTemplateExtraFieldInline, PassportAttachmentInline]

    fieldsets = (
        (None, {'fields': ('owner_target', 'version')}),
        ("Разработчики паспорта", {'fields': ('created_by', 'created_at', 'updated_by', 'updated_at')}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'device_template', 'component_template'
        )

    def get_owner_name(self, obj):
        if getattr(obj, 'device_template', None):
            owner = obj.device_template
            prefix = "Паспорт прибора"
        elif getattr(obj, 'component_template', None):
            owner = obj.component_template
            prefix = "Паспорт компонента"
        else:
            return "Ошибка"
        name = owner.short_name or ""
        return f"{prefix} {name} [{owner.designation}]".strip()
    get_owner_name.short_description = "Наименование"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        target = form.cleaned_data.get('owner_target')
        with transaction.atomic():
            DeviceTemplate.objects.filter(passport_template=obj).update(passport_template=None)
            ComponentTemplate.objects.filter(passport_template=obj).update(passport_template=None)
            if target:
                if target.startswith('device_'):
                    DeviceTemplate.objects.filter(
                        id=int(target.replace('device_', ''))
                    ).update(passport_template=obj)
                elif target.startswith('component_'):
                    ComponentTemplate.objects.filter(
                        id=int(target.replace('component_', ''))
                    ).update(passport_template=obj)
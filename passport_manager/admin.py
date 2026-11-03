from django.contrib import admin
from django.db import transaction
from django import forms
from django.db.models import Q 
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
    list_display  = ('name', 'component_type', 'name_full', 'category')
    list_filter   = ('category', 'component_type')
    search_fields = ('name', 'name_full')


class PassportTemplateForm(forms.ModelForm):
    """Форма с одним объединённым списком приборов и компонентов."""
    owner_target = forms.ChoiceField(
        required=False,
        label="Владелец паспорта (Изделие)",
        help_text="Выберите прибор или компонент, которому принадлежит этот паспорт. Занятые изделия скрыты."
    )

    class Meta:
        model = PassportTemplate
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # 1. Собираем Свободные Приборы (у которых passport_template либо пустой, либо равен текущему)
        devices = DeviceTemplate.objects.filter(
            Q(passport_template__isnull=True) | Q(passport_template=self.instance)
        )
        # 2. Собираем Свободные Компоненты
        components = ComponentTemplate.objects.filter(
            Q(passport_template__isnull=True) | Q(passport_template=self.instance)
        )

        # 3. Формируем единый красивый список вариантов choices
        choices = [('', '— выберите изделие —')]
        
        choices.extend([
            (f"device_{d.id}", f"[Прибор] {d.device_key} ({d.name or 'Без названия'})") 
            for d in devices
        ])
        
        choices.extend([
            (f"component_{c.id}", f"[Компонент] {c.name} {f'({c.name_full})' if c.name_full else ''}") 
            for c in components
        ])

        self.fields['owner_target'].choices = choices

        # 4. Если мы редактируем существующий паспорт, выставляем текущего владельца по умолчанию
        if self.instance and self.instance.pk:
            if hasattr(self.instance, 'device_template') and self.instance.device_template:
                self.initial['owner_target'] = f"device_{self.instance.device_template.id}"
            elif hasattr(self.instance, 'component_template') and self.instance.component_template:
                self.initial['owner_target'] = f"component_{self.instance.component_template.id}"


@admin.register(PassportTemplate)
class PassportTemplateAdmin(admin.ModelAdmin):
    form = PassportTemplateForm
    
    list_display = (
        'id', 'title', 'get_owner_type', 'get_owner_name',
        'version', 'rows_count'
    )
    search_fields = ('title',)
    inlines = [PassportTemplateRowInline]

    fieldsets = (
        ("Привязка к каталогу", {
            'fields': ('owner_target',),
        }),
        ("Основная информация паспорта", {
            'fields': ('title', 'version', 'meta_schema'),
        }),
        ("Авторы и даты", {
            'fields': ('created_by', 'created_at', 'updated_by', 'updated_at'),
        }),
    )

    def rows_count(self, obj):
        return obj.rows.count()
    rows_count.short_description = "Строк"

    def get_owner_type(self, obj):
        if hasattr(obj, 'device_template') and obj.device_template: return "Прибор"
        if hasattr(obj, 'component_template') and obj.component_template: return "Компонент"
        return "—"
    get_owner_type.short_description = "Тип"

    def get_owner_name(self, obj):
        if hasattr(obj, 'device_template') and obj.device_template: return obj.device_template.device_key
        if hasattr(obj, 'component_template') and obj.component_template: return obj.component_template.name
        return "Не привязан"
    get_owner_name.short_description = "Владелец"

    def save_model(self, request, obj, form, change):
        """Атомарно сохраняем паспорт и переназначаем связи в зависимости от выбора."""
        super().save_model(request, obj, form, change)
        
        target = form.cleaned_data.get('owner_target')

        with transaction.atomic():
            # Шаг A. Сбрасываем старые привязки этого паспорта, если они где-то были
            DeviceTemplate.objects.filter(passport_template=obj).update(passport_template=None)
            ComponentTemplate.objects.filter(passport_template=obj).update(passport_template=None)

            # Шаг B. Записываем новую связь на основе префикса
            if target:
                if target.startswith('device_'):
                    device_id = int(target.replace('device_', ''))
                    DeviceTemplate.objects.filter(id=device_id).update(passport_template=obj)
                
                elif target.startswith('component_'):
                    component_id = int(target.replace('component_', ''))
                    ComponentTemplate.objects.filter(id=component_id).update(passport_template=obj)
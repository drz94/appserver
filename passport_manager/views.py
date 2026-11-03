import json
import uuid
from datetime import datetime

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    PassportTemplate,
    PassportTemplateRow,
)
from staff.models import Employee

from .constants import (
    CATEGORY_CHOICES,
    COMPONENT_TYPE_CATEGORY,
    COMPONENT_TYPE_CHOICES,
    COMPONENT_TYPES_BY_CATEGORY,
    DEVICE_TYPE_CHOICES,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_model_schema(model):
    """Return a JSON-friendly description of a model's fields."""
    schema = {}
    for field in model._meta.fields:
        schema[field.name] = {
            "verbose_name": str(field.verbose_name),
            "type": field.get_internal_type(),
            "choices": [
                {"value": v, "label": str(l)}
                for v, l in (field.choices or [])
            ],
        }
    return schema


def _get_or_create_passport(obj):
    """Return the passport template for a device/component, creating one if missing."""
    if obj.passport_template:
        return obj.passport_template

    if isinstance(obj, DeviceTemplate):
        tpl = PassportTemplate.objects.create(title=f"Паспорт {obj.device_key}")
    else:
        tpl = PassportTemplate.objects.create(title=f"Паспорт {obj.name}")

    obj.passport_template = tpl
    obj.save(update_fields=['passport_template'])
    return tpl


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def passport_manager_home(request):
    """Render the passport manager overview page with device/component trees."""
    templates = (
        DeviceTemplate.objects
        .prefetch_related('components')
        .select_related('passport_template')
        .all()
    )

    devices_tree = {}
    component_tree = {}
    attached_component_ids = set()

    for t in templates:
        dev_type = t.get_device_type_display() or "Приборы"
        devices_tree.setdefault(dev_type, {})

        categories = {}

        for ct in t.components.all():
            attached_component_ids.add(ct.id)
            cat_name = ct.get_category_display()

            categories.setdefault(cat_name, {})
            categories[cat_name][ct.name] = {
                "id": ct.id,
                "name": ct.name,
                "name_full": ct.name_full,
            }

            bucket = component_tree.setdefault(cat_name, {})
            if ct.name not in bucket:
                bucket[ct.name] = {
                    "id": ct.id,
                    "name_full": ct.name_full,
                    "devices": [],
                }
            if t.device_key not in bucket[ct.name]["devices"]:
                bucket[ct.name]["devices"].append(t.device_key)

        devices_tree[dev_type][t.device_key] = {
            "id": t.id,
            "name": t.name,
            "name_full": t.name_full,
            "categories": categories,
        }

    unattached = (
        ComponentTemplate.objects
        .select_related('passport_template')
        .exclude(id__in=attached_component_ids)
    )

    if unattached.exists():
        group = {}
        for ct in unattached:
            cat_name = ct.get_category_display()

            group.setdefault(cat_name, {})
            group[cat_name][ct.name] = {
                "id": ct.id,
                "name": ct.name,
                "name_full": ct.name_full,
            }

            component_tree.setdefault(cat_name, {})
            if ct.name not in component_tree[cat_name]:
                component_tree[cat_name][ct.name] = {
                    "id": ct.id,
                    "name_full": ct.name_full,
                    "devices": [],
                }

        devices_tree["Прочие"] = {
            "": {"name": "", "name_full": "", "categories": group}
        }

    devices_tree = dict(
        sorted(devices_tree.items(), key=lambda kv: (kv[0] == "Прочие", kv[0]))
    )

    try:
        employees_tech = list(
            Employee.objects.filter(role='technologist').values('id', 'full_name')
        )
        employees_all = list(
            Employee.objects
            .filter(role__in=['technologist', 'master'])
            .values('id', 'full_name')
        )
    except Exception:
        employees_tech, employees_all = [], []

    global_schemas = {
        "device":      get_model_schema(DeviceTemplate),
        "component":   get_model_schema(ComponentTemplate),
        "passport":    get_model_schema(PassportTemplate),
        "employees_all_technologist": employees_tech,
        "employees_technologist":     employees_all,
        "all_available_components": list(
            ComponentTemplate.objects.all()
            .values('id', 'name', 'name_full', 'category', 'component_type')
        ),
        "component_type_category":     COMPONENT_TYPE_CATEGORY,
        "component_types_by_category": COMPONENT_TYPES_BY_CATEGORY,
    }

    data = {
        'title': 'Паспорта',
        'devices_tree': devices_tree,
        'component_tree': component_tree,
        'version': '1.0',
        'global_schemas_json': json.dumps(global_schemas),
    }
    return render(request, 'passport_manager/passport_manager_home.html', data)


# ---------------------------------------------------------------------------
# Create APIs
# ---------------------------------------------------------------------------

@require_POST
def create_device_api(request):
    """Create a new device template along with its base passport template."""
    try:
        body = json.loads(request.body)
        device_key = (body.get('device_key') or '').strip()
        name = (body.get('name') or '').strip()

        if not device_key:
            return JsonResponse(
                {'success': False, 'error': 'Наименование прибора не может быть пустым'},
                status=400,
            )

        if DeviceTemplate.objects.filter(device_key=device_key).exists():
            return JsonResponse(
                {'success': False, 'error': 'Прибор уже существует'},
                status=400,
            )

        with transaction.atomic():
            # 1. Сначала создаём независимый шаблон паспорта
            tpl = PassportTemplate.objects.create(
                title=f"Технологический паспорт сборки {device_key}",
                version=1,
            )
            # 2. Привязываем созданный паспорт к новому прибору
            dt = DeviceTemplate.objects.create(
                device_key=device_key,
                name=name,
                device_type='1axis',
                passport_template=tpl,
            )
            PassportTemplateRow.objects.create(
                template=tpl,
                order=1,
                operation='Входной контроль',
                content='Проверка комплектации деталей перед сборкой',
                norm='Соотв',
            )

        return JsonResponse({
            'success': True,
            'device_id': dt.id,
            'template_id': tpl.id,
            'device_key': device_key,
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def create_component_api(request):
    """Create a new component template along with its base passport template."""
    try:
        body = json.loads(request.body)
        name = (body.get('name') or '').strip()

        if not name:
            name = f"Новый компонент {uuid.uuid4().hex[:6]}"

        if ComponentTemplate.objects.filter(name=name).exists():
            return JsonResponse(
                {'success': False, 'error': 'Компонент с таким именем уже есть'},
                status=400,
            )

        with transaction.atomic():
            # 1. Создаём шаблон паспорта
            tpl = PassportTemplate.objects.create(
                title=f"Технологический паспорт изготовления {name}",
                version=1,
            )
            # 2. Связываем его с новым компонентом
            ct = ComponentTemplate.objects.create(
                category='units',
                name=name,
                name_full='',
                component_type='',
                passport_template=tpl,
            )
            PassportTemplateRow.objects.create(
                template=tpl,
                order=1,
                operation='Входной контроль',
                content='Проверка внешнего вида',
                norm='Соотв',
            )

        return JsonResponse({
            'success': True,
            'component_id': ct.id,
            'template_id': tpl.id,
            'name': name,
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


# ---------------------------------------------------------------------------
# Template rows
# ---------------------------------------------------------------------------

@require_POST
def save_template_rows_api(request):
    """Replace all rows of a passport template with the provided set."""
    body = json.loads(request.body)
    obj_type = body.get('object_type')
    obj_id = body.get('object_id')
    rows = body.get('rows', [])
    template_id = body.get('template_id')

    if not obj_id or not obj_type:
        return JsonResponse({'success': False, 'error': 'Не указан объект'}, status=400)

    with transaction.atomic():
        tpl = (
            PassportTemplate.objects
            .filter(id=template_id)
            .select_for_update()
            .first()
            if template_id else None
        )

        if tpl is None:
            if obj_type == 'device':
                obj = get_object_or_404(DeviceTemplate, id=obj_id)
            else:
                obj = get_object_or_404(ComponentTemplate, id=obj_id)
            tpl = _get_or_create_passport(obj)

        tpl.rows.all().delete()

        rows_to_create = [
            PassportTemplateRow(
                template=tpl,
                order=i,
                operation=r.get('operation', ''),
                content=r.get('content', ''),
                norm=r.get('norm', 'Соотв'),
            )
            for i, r in enumerate(rows, start=1)
        ]
        PassportTemplateRow.objects.bulk_create(rows_to_create)

    return JsonResponse({'success': True, 'template_id': tpl.id})


def get_template_rows_api(request):
    """Return template metadata and rows for a device or component."""
    device_id = request.GET.get('device_template_id')
    component_id = request.GET.get('component_template_id')

    template = None
    meta = {}

    try:
        employees_tech = list(
            Employee.objects.filter(role='technologist').values('id', 'full_name')
        )
        employees_all = list(
            Employee.objects
            .filter(role__in=['technologist', 'master'])
            .values('id', 'full_name')
        )
    except Exception:
        employees_tech, employees_all = [], []

    if device_id:
        obj = get_object_or_404(DeviceTemplate, id=device_id)
        template = obj.passport_template  # Прямое обращение: OneToOne на DeviceTemplate
        title_prefix = f"Шаблон паспорта прибора: {obj.device_key}"

        all_components_list = list(
            ComponentTemplate.objects.all()
            .values('id', 'name', 'name_full', 'category', 'component_type')
        )

        meta = {
            "obj_type": "device",
            "obj_id": obj.id,
            "name": obj.device_key,
            "name_full": obj.name_full,
            "device_type": obj.device_type,
            "title": template.title if template else "",
            "version": template.version if template else 0,
            "created_by_id": template.created_by_id if template else None,
            "updated_by_id": template.updated_by_id if template else None,
            "created_date": (
                template.created_at.strftime('%Y-%m-%d')
                if template and template.created_at else ""
            ),
            "updated_date": (
                template.updated_at.strftime('%Y-%m-%d')
                if template and template.updated_at else ""
            ),
            "schema": {
                "device": get_model_schema(DeviceTemplate),
                "passport": get_model_schema(PassportTemplate),
            },
        }
        meta["current_components"] = list(
            obj.components.values_list('id', flat=True)
        )
        meta["all_available_components"] = all_components_list

    elif component_id:
        obj = get_object_or_404(ComponentTemplate, id=component_id)
        template = obj.passport_template
        title_prefix = f"Шаблон паспорта компонента: {obj.name}"

        # Собираем список ВСЕХ приборов для выпадающего списка Применяемости
        all_devices_list = list(
            DeviceTemplate.objects.all().values('id', 'device_key', 'name', 'device_type')
        )

        meta = {
            "obj_type": "component",
            "obj_id": obj.id,
            "name": obj.name,
            "name_full": obj.name_full,
            "category": obj.category,
            "component_type": obj.component_type,
            "title": template.title if template else "",
            "version": template.version if template else 0,
            "created_by_id": template.created_by_id if template else None,
            "updated_by_id": template.updated_by_id if template else None,
            "created_date": template.created_at.strftime('%Y-%m-%d') if template and template.created_at else "",
            "updated_date": template.updated_at.strftime('%Y-%m-%d') if template and template.updated_at else "",
            "schema": {
                "component": get_model_schema(ComponentTemplate),
                "passport": get_model_schema(PassportTemplate),
            },
        }

        # Передаем данные для унифицированной нижней таблицы компонента
        meta["all_available_devices"] = all_devices_list
        # ID приборов, в которые данный компонент уже включен
        meta["current_device_usage_ids"] = list(obj.device_templates.values_list('id', flat=True))
        
        meta["all_component_types"] = [
            {"value": code, "label": label, "category": COMPONENT_TYPE_CATEGORY.get(code)}
            for code, label in COMPONENT_TYPE_CHOICES
        ]
    else:
        return JsonResponse({"success": False, "error": "Не указан ID"}, status=400)

    meta["employees_all_technologist"] = employees_tech
    meta["employees_technologist"] = employees_all

    if not template:
        return JsonResponse({
            "success": True,
            "has_template": False,
            "title": title_prefix,
            "message": "Шаблон паспорта ещё не создан.",
            "meta": meta,
        })

    rows_data = [
        {
            "id": r.id,
            "order": r.order,
            "operation": r.operation,
            "content": r.content,
            "norm": r.norm,
        }
        for r in template.rows.all()
    ]

    return JsonResponse({
        "success": True,
        "has_template": True,
        "template_id": template.id,
        "title": template.title or title_prefix,
        "version": template.version,
        "rows": rows_data,
        "meta": meta,
    })


# ---------------------------------------------------------------------------
# Template metadata
# ---------------------------------------------------------------------------

@require_POST
def save_template_meta_api(request):
    """Persist template metadata (title, version, dates, author) and object fields."""
    body = json.loads(request.body)
    obj_type = body.get('object_type')
    obj_id = body.get('object_id')
    template_id = body.get('template_id')
    meta = body.get('meta', {})

    if not obj_id or not obj_type:
        return JsonResponse({'success': False, 'error': 'Не указан объект'}, status=400)

    with transaction.atomic():
        if obj_type == 'device':
            obj = get_object_or_404(DeviceTemplate, id=obj_id)
        else:
            obj = get_object_or_404(ComponentTemplate, id=obj_id)

        tpl = _get_or_create_passport(obj)

        # --- Passport template fields ---
        title = meta.get('title')
        if title:
            tpl.title = title

        version = meta.get('version')
        if version:
            try:
                tpl.version = int(version)
            except (TypeError, ValueError):
                pass

        schema = meta.get('meta_schema')
        if isinstance(schema, list):
            tpl.meta_schema = schema

        if 'created_by_id' in meta:
            tpl.created_by_id = meta['created_by_id'] or None
        if 'updated_by_id' in meta:
            tpl.updated_by_id = meta['updated_by_id'] or None

        if 'created_date' in meta:
            val = meta['created_date']
            if val:
                try:
                    naive = datetime.strptime(val, '%Y-%m-%d')
                    tpl.created_at = timezone.make_aware(naive)
                except ValueError:
                    pass
            else:
                tpl.created_at = None

        if 'updated_date' in meta:
            val = meta['updated_date']
            if val:
                try:
                    naive = datetime.strptime(val, '%Y-%m-%d')
                    tpl.updated_at = timezone.make_aware(naive)
                except ValueError:
                    pass
            else:
                tpl.updated_at = None

        tpl.save()

        # --- Source object fields ---
        if meta.get('type_name'):
            if obj_type == 'device':
                obj.device_key = meta['type_name']
            else:
                obj.name = meta['type_name']

        if meta.get('type_name_full'):
            obj.name_full = meta['type_name_full']

        if meta.get('type_category') and obj_type == 'component':
            obj.category = meta['type_category']

        if meta.get('type_device_type'):
            if obj_type == 'device':
                obj.device_type = meta['type_device_type']
            else:
                obj.component_type = meta['type_device_type']

        try:
            obj.save()
        except IntegrityError as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)

    return JsonResponse({'success': True, 'template_id': tpl.id})


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

@require_POST
def delete_template_api(request):
    """Delete a device or component template (cascade removes its passport)."""
    body = json.loads(request.body)
    obj_type = body.get('object_type')
    obj_id = body.get('object_id')

    try:
        with transaction.atomic():
            if obj_type == 'device':
                obj = get_object_or_404(DeviceTemplate, id=obj_id)
            else:
                obj = get_object_or_404(ComponentTemplate, id=obj_id)

            # Поскольку on_delete=SET_NULL, удаление прибора/компонента
            # оставит паспорт "сиротой". Удаляем паспорт явно, затем объект.
            if obj.passport_template:
                obj.passport_template.delete()
            obj.delete()

        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse(
            {'success': False, 'error': f'Ошибка удаления: {str(e)}'},
            status=500,
        )


# ---------------------------------------------------------------------------
# Device composition
# ---------------------------------------------------------------------------

@require_POST
def save_device_components_api(request):
    """Сохраняет состав компонентов для конкретного прибора."""
    try:
        body = json.loads(request.body)
        device_id = body.get('device_id')
        component_ids = body.get('component_ids', [])

        if not device_id:
            return JsonResponse(
                {'success': False, 'error': 'Не указан ID прибора'},
                status=400,
            )

        with transaction.atomic():
            device = get_object_or_404(DeviceTemplate, id=device_id)
            device.components.set(component_ids)

        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse(
            {'success': False, 'error': f'Ошибка сохранения состава: {str(e)}'},
            status=500,
        )
        
@require_POST
def save_component_usage_api(request):
    """Сохраняет применяемость (в какие приборы входит данный компонент)."""
    try:
        body = json.loads(request.body)
        component_id = body.get('component_id')
        device_ids = body.get('device_ids', []) # Список ID приборов, куда входит компонент

        if not component_id:
            return JsonResponse({'success': False, 'error': 'Не указан ID компонента'}, status=400)

        with transaction.atomic():
            component = get_object_or_404(ComponentTemplate, id=component_id)
            # Перезаписываем обратную ManyToMany связь
            component.device_templates.set(device_ids)
            
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Ошибка сохранения применяемости: {str(e)}'}, status=500)
import json

from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from collections import defaultdict

from passport_manager.models import (
    DeviceTemplate, ComponentTemplate,
    PassportTemplate, PassportTemplateRow,
)


def passport_manager_home(request):
    templates = DeviceTemplate.objects.prefetch_related('components').all()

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

            # категории для дерева приборов
            categories.setdefault(cat_name, {})
            categories[cat_name][ct.name] = {
                "id": ct.id,
                "name": ct.name,
                "name_full": ct.name_full,
            }

            # component_tree — через setdefault
            bucket = component_tree.setdefault(cat_name, {})
            if ct.name not in bucket:
                bucket[ct.name] = {
                    "id": ct.id,
                    "name_full": ct.name_full,
                    "devices": [],
                }
            if t.device_key not in bucket[ct.name]["devices"]:
                bucket[ct.name]["devices"].append(t.device_key)

        # сам прибор в devices_tree
        devices_tree[dev_type][t.device_key] = {
            "id": t.id,
            "name": t.name,
            "name_full": t.name_full,
            "categories": categories,
        }

    # Свободные
    unattached = ComponentTemplate.objects.exclude(id__in=attached_component_ids)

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

    # Сортировка: "Прочие" — внизу
    devices_tree = dict(sorted(
        devices_tree.items(),
        key=lambda kv: (kv[0] == "Прочие", kv[0])
    ))

    data = {
        'title': 'Паспорта',
        'devices_tree': devices_tree,
        'component_tree': component_tree,
        'version': '1.0',
    }
    return render(request, 'passport_manager/passport_manager_home.html', data)

@require_POST
def save_template_rows_api(request):
    body = json.loads(request.body)
    obj_type    = body.get('object_type')
    obj_id      = body.get('object_id')
    rows        = body.get('rows', [])
    template_id = body.get('template_id')

    if not obj_id or not obj_type:
        return JsonResponse({'success': False, 'error': 'Не указан объект'}, status=400)

    tpl = PassportTemplate.objects.filter(id=template_id).first() if template_id else None

    if tpl is None:
        if obj_type == 'device':
            obj = get_object_or_404(DeviceTemplate, id=obj_id)
            tpl, _ = PassportTemplate.objects.get_or_create(
                device_template=obj,
                defaults={'title': f"Паспорт {obj.device_key}"},
            )
        else:
            obj = get_object_or_404(ComponentTemplate, id=obj_id)
            tpl, _ = PassportTemplate.objects.get_or_create(
                component_template=obj,
                defaults={'title': f"Паспорт {obj.name}"},
            )

    # Пересохраняем строки
    tpl.rows.all().delete()
    for i, r in enumerate(rows, start=1):
        PassportTemplateRow.objects.create(
            template=tpl,
            order=i,
            operation=r.get('operation', ''),
            content=r.get('content', ''),
            norm=r.get('norm', ''),
        )

    return JsonResponse({'success': True, 'template_id': tpl.id})
def get_template_rows_api(request):
    device_id = request.GET.get('device_template_id')
    component_id = request.GET.get('component_template_id')

    template = None
    meta = {}

    if device_id:
        obj = get_object_or_404(DeviceTemplate, id=device_id)
        template = getattr(obj, 'passport_template', None)
        title_prefix = f"Шаблон паспорта прибора: {obj.device_key}"
        meta = {
            "category": "Прибор",
            "name": obj.device_key,
            "name_full": obj.name_full,
            "device_type": obj.get_device_type_display(),
            "title": template.title if template else "",
            "meta_schema": template.meta_schema if template else [],
            "version": template.version if template else 0,
            "created_by": str(template.created_by) if template and template.created_by else "—",
            "created_at": template.created_at.strftime('%d.%m.%Y %H:%M') if template else "",
            "updated_by": str(template.updated_by) if template and template.updated_by else "—",
            "updated_at": template.updated_at.strftime('%d.%m.%Y %H:%M') if template else "",
        }
    elif component_id:
        obj = get_object_or_404(ComponentTemplate, id=component_id)
        template = getattr(obj, 'passport_template', None)
        title_prefix = f"Шаблон паспорта компонента: {obj.name}"
        meta = {
            "category": obj.get_category_display(),
            "name": obj.name,
            "name_full": obj.name_full,
            "device_type": "—",
            "title": template.title if template else "",
            "meta_schema": template.meta_schema if template else [],
            "version": template.version if template else 0,
            "created_by": str(template.created_by) if template and template.created_by else "—",
            "created_at": template.created_at.strftime('%d.%m.%Y %H:%M') if template else "",
            "updated_by": str(template.updated_by) if template and template.updated_by else "—",
            "updated_at": template.updated_at.strftime('%d.%m.%Y %H:%M') if template else "",
        }
    else:
        return JsonResponse({"success": False, "error": "Не указан ID"}, status=400)

    if not template:
        return JsonResponse({
            "success": True,
            "has_template": False,
            "title": title_prefix,
            "message": "Шаблон паспорта ещё не создан.",
            "meta": meta,
        })

    rows_data = [{
        "id": r.id,
        "order": r.order,
        "operation": r.operation,
        "content": r.content,
        "norm": r.norm,
    } for r in template.rows.all()]

    return JsonResponse({
        "success": True,
        "has_template": True,
        "template_id": template.id,
        "title": template.title or title_prefix,
        "version": template.version,
        "rows": rows_data,
        "meta": meta,
    })


@require_POST
def save_template_meta_api(request):
    body = json.loads(request.body)
    obj_type    = body.get('object_type')
    obj_id      = body.get('object_id')
    template_id = body.get('template_id')
    meta        = body.get('meta', {})

    if not obj_id or not obj_type:
        return JsonResponse({'success': False, 'error': 'Не указан объект'}, status=400)

    tpl = PassportTemplate.objects.filter(id=template_id).first() if template_id else None

    if tpl is None:
        if obj_type == 'device':
            obj = get_object_or_404(DeviceTemplate, id=obj_id)
            tpl, _ = PassportTemplate.objects.get_or_create(
                device_template=obj,
                defaults={'title': f"Паспорт {obj.device_key}"},
            )
        else:
            obj = get_object_or_404(ComponentTemplate, id=obj_id)
            tpl, _ = PassportTemplate.objects.get_or_create(
                component_template=obj,
                defaults={'title': f"Паспорт {obj.name}"},
            )

    tpl.title = meta.get('title', tpl.title)
    tpl.version = meta.get('version', tpl.version)
    schema = meta.get('meta_schema')
    if isinstance(schema, list):
        tpl.meta_schema = schema
    tpl.save()

    return JsonResponse({'success': True, 'template_id': tpl.id})


@require_POST
def delete_template_api(request):
    body = json.loads(request.body)
    obj_type = body.get('object_type')
    obj_id   = body.get('object_id')

    if obj_type == 'device':
        obj = get_object_or_404(DeviceTemplate, id=obj_id)
    else:
        obj = get_object_or_404(ComponentTemplate, id=obj_id)

    tpl = getattr(obj, 'passport_template', None)
    if tpl:
        tpl.delete()

    return JsonResponse({'success': True})
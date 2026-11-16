import json
from django.shortcuts import render
from django.http import JsonResponse
from passport_manager.models import DeviceTemplate
from .models import DeviceCalculationConfig
from . import json_utils


def _get_configs_tree():
    """
    Собирает дерево:
    Категория (ОИУС/ТИУС) -> Децимальный номер прибора -> Список конфигураций
    """
    tree = {}
    configs = (
        DeviceCalculationConfig.objects
        .select_related('device_template')
        .all()
    )

    # Сортируем по категории, децимальному номеру и названию конфигурации
    sorted_configs = sorted(
        configs,
        key=lambda c: (
            c.device_template.get_category_display() or "ЯЯЯ",
            (c.device_template.designation or "").lower(),
            (c.name or "").lower(),
        )
    )

    for cfg in sorted_configs:
        dev = cfg.device_template
        cat = dev.get_category_display() or "Без категории"
        dev_label = f"{dev.short_name} [{dev.designation}]" if dev.short_name else dev.designation

        tree.setdefault(cat, {}).setdefault(dev_label, []).append({
            "id": cfg.id,
            "title": cfg.name,
        })

    return {"devices_tree": tree}


def _get_available_devices():
    """Список приборов из passport_manager для выпадающего списка в модалке создания."""
    devs = DeviceTemplate.objects.all().order_by('category', 'designation')
    return [
        {
            "value": d.id,
            "label": f"{d.short_name} [{d.designation}]" if d.short_name else d.designation,
        }
        for d in devs
    ]


def configuration_manager_home(request):
    trees = _get_configs_tree()
    devices_schema = json_utils.read_schema()

    # Собираем словарь конфигураций по ID для быстрого открытия в JS
    configs_map = {}
    for cfg in DeviceCalculationConfig.objects.select_related('device_template').all():
        settings_data = dict(cfg.settings) if cfg.settings else {}
        settings_data["DevType"] = cfg.device_template.designation
        settings_data["ConfigName"] = cfg.name
        configs_map[cfg.id] = settings_data

    context = {
        'title': 'Конфигурации',
        'header': 'Редактор конфигураций приборов',
        'devices_tree': trees["devices_tree"],
        'configs_data': configs_map,
        'available_devices': _get_available_devices(),
        'devices_schema': devices_schema["properties"],
        'version': '2.0',
    }
    return render(request, 'configuration_manager/configuration_manager_home.html', context)


def create_config(request):
    """Создание новой конфигурации для выбранного прибора."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        values = data.get('values') or {}
        device_id = values.get('device_template_id')
        name = (values.get('name') or '').strip()

        if not device_id or not name:
            return JsonResponse({'success': False, 'error': 'Выберите прибор и укажите название'}, status=400)

        device = DeviceTemplate.objects.get(id=device_id)
        if DeviceCalculationConfig.objects.filter(device_template=device, name=name).exists():
            return JsonResponse({'success': False, 'error': f'Конфигурация «{name}» у этого прибора уже есть'}, status=400)

        # Начальные настройки по умолчанию (как в вашей схеме)
        default_settings = {
            "DevType": device.designation,
            "GyroAxesCount": 1,
            "AccAxesCount": 0,
            "GyroScale": [""],
            "AccScale": [],
            "Description": "",
        }

        cfg = DeviceCalculationConfig.objects.create(
            device_template=device,
            name=name,
            settings=default_settings,
        )

        config_payload = dict(cfg.settings)
        config_payload["ConfigName"] = cfg.name

        return JsonResponse({
            'success': True,
            'object_id': cfg.id,
            'config_data': config_payload,
            'trees': _get_configs_tree(),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def edit_config(request):
    """Сохранение изменений в параметрах конфигурации."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        config_id = data.get('config_id')
        new_settings = dict(data.get('device_data') or {})

        if not config_id:
            return JsonResponse({'success': False, 'error': 'Не передан ID конфигурации'}, status=400)

        cfg = DeviceCalculationConfig.objects.select_related('device_template').get(id=config_id)

        # Если разрешили менять название конфигурации в форме — обновляем его
        new_name = (new_settings.pop('ConfigName', None) or cfg.name).strip()
        new_settings["DevType"] = cfg.device_template.designation

        cfg.name = new_name
        cfg.settings = new_settings
        cfg.save()

        return JsonResponse({
            'success': True,
            'trees': _get_configs_tree(),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def delete_config(request):
    """Удаление конкретной конфигурации (сам прибор в passport_manager остаётся)."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        config_id = data.get('config_id')

        if not config_id:
            return JsonResponse({'success': False, 'error': 'Не передан ID конфигурации'}, status=400)

        DeviceCalculationConfig.objects.filter(id=config_id).delete()
        return JsonResponse({
            'success': True,
            'trees': _get_configs_tree(),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
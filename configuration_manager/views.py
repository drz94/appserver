import json
from django.shortcuts import render
from django.http import JsonResponse
from passport_manager.models import DeviceTemplate
from . import json_utils

def configuration_manager_home(request):
    templates = DeviceTemplate.objects.all()
    devices = {}

    for t in templates:
        settings_data = dict(t.settings) if t.settings else {}
        settings_data["DevType"] = t.designation
        devices[t.designation] = settings_data

    sorted_devices = dict(sorted(devices.items()))
    devices_schema = json_utils.read_schema()

    if "DevType" in devices_schema.get("properties", {}):
        devices_schema["properties"]["DevType"]["title"] = str(
            DeviceTemplate._meta.get_field("designation").verbose_name
        )

    context = {
        'title': 'Конфигурации',
        'header': 'Редактор конфигураций приборов',
        'devices': sorted_devices,
        'devices_schema': devices_schema["properties"],
        'version': '2.0',
    }
    return render(request, 'configuration_manager/configuration_manager_home.html', context)


def edit_device(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        device_name = (data.get('device_name') or '').strip()
        new_device_data = dict(data.get('device_data') or {})

        if not device_name or not new_device_data:
            return JsonResponse({'status': 'error', 'message': 'Missing data'}, status=400)

        new_designation = (new_device_data.get("DevType") or device_name).strip()
        # Жёстко синхронизируем DevType внутри JSON-настроек
        new_device_data["DevType"] = new_designation

        DeviceTemplate.objects.update_or_create(
            designation=device_name,
            defaults={
                "designation": new_designation,
                "settings": new_device_data,
            },
        )

        return JsonResponse({'status': 'ok'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


def delete_device(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        device_name = (data.get('device_name') or '').strip()

        if not device_name:
            return JsonResponse({'status': 'error', 'message': 'Missing device_name'}, status=400)

        DeviceTemplate.objects.filter(designation=device_name).delete()
        return JsonResponse({'status': 'ok'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
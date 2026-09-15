import json
from django.shortcuts import render
from django.http import JsonResponse
from passport_manager.models import DeviceTemplate 
from . import json_utils                     

def configuration_manager_home(request):
    templates = DeviceTemplate.objects.all() 
    devices = {}
    for t in templates:
        devices[t.device_key] = t.settings if t.settings else {}  #
    sorted_devices = dict(sorted(devices.items()))
    devices_schema = json_utils.read_schema()
    
    context = {
        'title': 'Конфигурации',
        'header': 'Менеджер конфигураций приборов',
        'devices': sorted_devices,
        'devices_schema': devices_schema["properties"],
        'version': '2.0'
    }
    
    return render(request, 'configuration_manager/configuration_manager_home.html', context)


def edit_device(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            device_name = data.get('device_name')
            new_device_data = data.get('device_data')
            
            if not device_name or not new_device_data:
                return JsonResponse({'status': 'error', 'message': 'Missing data'}, status=400)
            template, created = DeviceTemplate.objects.update_or_create(
                device_key=device_name,
                defaults={
                    'settings': new_device_data
                }
            )
            
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
            
    return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)


def delete_device(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            device_name = data.get('device_name')
            
            if not device_name:
                return JsonResponse({'status': 'error'}, status=400)
            DeviceTemplate.objects.filter(device_key=device_name).delete()
            return JsonResponse({'status': 'ok'})
            
        except Exception as e:
            return JsonResponse({'status': 'error'}, status=400)

    return JsonResponse({'status': 'error'}, status=405)
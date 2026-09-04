from django.shortcuts import render
from django.http import HttpResponse, JsonResponse
from . import json_utils

def configuration_manager_home(request):
    devices = json_utils.read_devices()
    sorted_devices = dict(sorted(devices.items()))
    devices_schema = json_utils.read_schema()
    print (devices_schema)
    context = {
        'title': 'Конфигурации',
        'header': 'Менеджер конфигураций приборов',
        'devices': sorted_devices,
        'devices_schema': devices_schema["properties"],
        'version': '2.0'
    }
    
    return render(request, 'configuration_manager/device_manager_home.html', context)


def edit_device(request):
    if request.method == 'POST':
        data = json_utils.read_from_url(request.body)
        device_name = data.get('device_name')
        new_device_data = data.get('device_data')
        if not new_device_data or new_device_data == "null":
            return JsonResponse({'status': 'error'}, status=400)
        #if not device_name or device_name == "null":
        #    return JsonResponse({'status': 'error'}, status=400)
        json_utils.save_device(device_name,new_device_data)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)


def delete_device(request):
    if request.method == 'POST':
        data = json_utils.read_from_url(request.body)
        device_name = data.get('device_name')
        #if not device_name or device_name == "null":
        #    return JsonResponse({'status': 'error'}, status=400)
        if json_utils.delete_device(device_name):
            return JsonResponse({'status': 'ok'})

    return JsonResponse({'status': 'error'}, status=400)
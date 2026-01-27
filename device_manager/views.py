from django.shortcuts import render
from django.http import HttpResponse
from . import json_utils

def device_manager_home(request):
    devices = json_utils.read_devices()
    devices_schema = json_utils.read_schema()
    context = {
        'title':    'Менеджер приборов',
        'devices':  devices,
        'devices_schema':   devices_schema["properties"],
        'version':  '1.0'
    }
    return render(request, 'device_manager/device_manager_home.html', context)
from django.shortcuts import render
from django.http import HttpResponse
from . import json_utils
def device_manager_home(request):
    devices = json_utils.read_devices()
    data = {
        'title': 'Менеджер приборов',
        'devices': devices,
        'version': '1.0'
    }
    return render(request, 'device_manager/device_manager_home.html', data)
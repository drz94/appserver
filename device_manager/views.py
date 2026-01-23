from django.shortcuts import render
from django.http import HttpResponse
from . import json_utils
from .forms import DeviceConfigForm
def device_manager_home(request):
    devices = json_utils.read_devices()
    form = DeviceConfigForm()
    context = {
        'title': 'Менеджер приборов',
        'devices': devices,
        'form':form,
        'version': '1.0'
    }
    return render(request, 'device_manager/device_manager_home.html', context)
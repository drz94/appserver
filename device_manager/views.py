from django.shortcuts import render
from django.http import HttpResponse

def device_manager_home(request):
    data = {
        'title': 'AppServer|Device Manager',
    }
    return render(request, 'device_manager/device_manager_home.html', data)

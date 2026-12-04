from django.shortcuts import render
from django.http import HttpResponse

def index(request):
    data = {
        'title': 'Главная',
        'header': 'Главная',
        'version': '29.0'
    }
    return render(request, 'main/index.html', data)

from django.shortcuts import render
from django.http import HttpResponse

def index(request):
    data = {
        'title': 'AppServer|home',
        'header': 'Главная'
    }
    return render(request, 'main/index.html', data)

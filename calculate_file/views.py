from django.shortcuts import render
from django.http import HttpResponse

def calculate_file_home(request):
    data = {
        'title': 'AppServer|Calculate File',
    }
    return render(request, 'calculate_file/calculate_file_home.html', data)

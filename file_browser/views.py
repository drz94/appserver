from django.shortcuts import render
from django.http import HttpResponse

def file_browser_home(request):
    data = {
        'title': 'AppServer|File Browser',
    }
    return render(request, 'file_browser/file_browser_home.html', data)

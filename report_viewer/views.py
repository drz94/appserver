from django.shortcuts import render
from django.http import HttpResponse

def report_viewer_home(request):
    data = {
        'title': 'AppServer|Report Viewer',
    }
    return render(request, 'report_viewer/report_viewer_home.html', data)

from django.shortcuts import render

def production_home(request):
    data = {
        'title': 'Производство',
        'header': 'Журнал приборов',
        'version': '1.0'
    }
    return render(request, 'production/production_home.html', data)
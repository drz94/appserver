from django.shortcuts import render

def passport_manager_home(request):
    data = {
        'title': 'Паспорта',
        'header': 'Редактор паспортов',
        'version': '1.0'
    }
    return render(request, 'passport_manager/passport_manager_home.html', data)
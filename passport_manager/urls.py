from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'passport_manager' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.passport_manager_home, name='home'),
]
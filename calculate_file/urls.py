from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'calculate_file' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.calculate_file_home, name='home'),
]

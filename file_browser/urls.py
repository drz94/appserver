from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'file_browser' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.file_browser_home, name='home'),
]


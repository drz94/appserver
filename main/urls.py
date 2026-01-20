from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'main' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.index, name='home'),
]


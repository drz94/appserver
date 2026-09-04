from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'production' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.production_home, name='home'),
]
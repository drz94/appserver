from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'report_viewer' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.report_viewer_home, name='home'),
]

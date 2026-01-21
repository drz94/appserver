from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from . import views

app_name = 'device_manager'

urlpatterns = [
    # Main page with optional device selection
    path('', views.device_manager_home, name='home'),
]
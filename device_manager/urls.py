from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from . import views

app_name = 'device_manager'

urlpatterns = [
    path('', views.device_manager_home, name='home'),
    path('update-device/', views.update_device, name='update_device'),
]
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from . import views

app_name = 'configuration_manager'

urlpatterns = [
    path('', views.configuration_manager_home, name='home'),
    path('edit-device/', views.edit_device, name='edit_device'),
    path('delete-device/', views.delete_device, name='delete_device'),
]
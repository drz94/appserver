from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from . import views

app_name = 'configuration_manager'

urlpatterns = [
    path('', views.configuration_manager_home, name='home'),
    path('create-config/', views.create_config, name='create_config'),
    path('edit-config/',   views.edit_config,   name='edit_config'),
    path('delete-config/', views.delete_config, name='delete_config'),
]
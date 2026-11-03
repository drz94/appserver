from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'passport_manager' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.passport_manager_home, name='home'),
    path('template-rows/', views.get_template_rows_api, name='template_rows'),
    path('save-template-rows/', views.save_template_rows_api, name='save_template_rows'),
    path('delete-template/', views.delete_template_api, name='delete_template'),
    path('save-template-meta/', views.save_template_meta_api, name='save_template_meta'),
    path('create-component/', views.create_component_api, name='create_component'),
    path('create-device/', views.create_device_api, name='create_device'),
    path('save-device-components/', views.save_device_components_api, name='save_device_components_api'),
    path('save-component-usage/', views.save_component_usage_api, name='save-component-usage_api')
]
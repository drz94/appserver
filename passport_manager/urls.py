from django.conf import settings

from django.urls import path, include
from . import views

app_name = 'passport_manager' #namespasing to use :home in htmls

urlpatterns = [
    path('', views.passport_manager_home, name='home'),
    path('template-rows/', views.get_template_rows_api, name='template_rows'),
    path('save-template/', views.save_template_api, name='save_template'),
    path('delete-template/', views.delete_template_api, name='delete_template'),
    path('create-object/', views.create_object_api, name='create_object'),
    path('get-schema/', views.get_schema_api, name='get_schema'),
]
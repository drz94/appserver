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
    path("check-attachment/", views.check_attachment_url_api, name="check_attachment_url"),
    path("<int:attachment_id>/", views.download_attachment_view, name="download_attachment"),
    path("browse-attachments/", views.browse_attachments_api, name="browse_attachments"),
    # Прямые ссылки на шаблоны (отражаются в адресной строке при выборе в дереве)
    path("device/<int:template_id>/",    views.passport_manager_home, {"obj_type": "device"},    name="open_device"),
    path("component/<int:template_id>/", views.passport_manager_home, {"obj_type": "component"}, name="open_component"),

]
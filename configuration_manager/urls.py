from django.urls import path

from . import views

app_name = "configuration_manager"

urlpatterns = [
    path("", views.configuration_manager_home, name="home"),
    path("config/<int:config_id>/", views.configuration_manager_home, name="open_config"),
    path("get-config/", views.get_config_api, name="get_config"),
    path("get-schema/", views.get_schema_api, name="get_schema"),
    path("create-config/", views.create_config_api, name="create_config"),
    path("save-config/", views.save_config_api, name="save_config"),
    path("delete-config/", views.delete_config_api, name="delete_config"),
]
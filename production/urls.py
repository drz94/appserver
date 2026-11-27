from django.urls import path
from . import views

app_name = "production"

urlpatterns = [
    path("", views.production_home, name="home"),
    path("get-instance/", views.get_instance_api, name="get_instance"),
    path("get-schema/", views.get_schema_api, name="get_schema"),
    path("create-instance/", views.create_instance_api, name="create_instance"),
    path("save-instance/", views.save_instance_api, name="save_instance"),
    path("delete-instance/", views.delete_instance_api, name="delete_instance"),
]

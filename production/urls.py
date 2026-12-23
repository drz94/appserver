from django.urls import path
from . import views

app_name = "production"

urlpatterns = [
    path("", views.production_home, name="home"),
    path("get-instance/", views.get_instance_api, name="get_instance"),
    path("get-schema/", views.get_schema_api, name="get_schema"),
    path("create-instance/", views.create_instance_api, name="create_instance"),
    path("save-instance/", views.save_instance_api, name="save_instance"),
    path("complete-operation/", views.complete_operation_api, name="complete_operation"),
    path("update-passport/", views.update_passport_api, name="update_passport"),
    path("documents/<int:document_id>/", views.download_document_view, name="download_document"),
    path("delete-instance/", views.delete_instance_api, name="delete_instance"),
    path("tree-leaves/", views.tree_leaves_api, name="tree_leaves"),
    path("tree-search/", views.tree_search_api, name="tree_search"),
    path("device/<int:instance_id>/",    views.production_home, {"obj_type": "device"},    name="open_device"),
    path("component/<int:instance_id>/", views.production_home, {"obj_type": "component"}, name="open_component"),

]

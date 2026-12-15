from django.urls import path
from . import views

app_name = "guidebook"

urlpatterns = [
    path("", views.index, name="index"),
    path("article/", views.article_api, name="article"),
    path("tree/", views.tree_api, name="tree"),
]
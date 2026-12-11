from django.urls import path
from . import views

app_name = "main"

urlpatterns = [
    path("", views.index, name="home"),
    path("production/tree/",          views.production_tree_api,          name="production_tree"),
    path("production/tree/leaves/",   views.production_tree_leaves_api,   name="production_tree_leaves"),
    path("production/tree/search/",   views.production_tree_search_api,   name="production_tree_search"),
    path("production/cards/",         views.production_cards_api,         name="production_cards"),
    path("production/preview/",       views.production_preview_api,       name="production_preview"),
    path("settings/",                 views.settings_view,                name="settings"),
    path("help/",                     views.help_view,                    name="help"),
]

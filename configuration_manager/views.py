"""HTTP-слой configuration_manager. Только маршрутизация и JSON-ответы."""
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from core_editor.http import handle_errors, json_body

from configuration_manager.services import crud, tree
from configuration_manager.services.card import get_config_details
from configuration_manager.services.fields import create_fields
from configuration_manager.services.sources import get_sources


def configuration_manager_home(request, config_id=None):
    """Главная страница редактора конфигураций.

    config_id приходит из прямой ссылки (/configs/config/12/) —
    JS по нему выберет конфигурацию в дереве после загрузки страницы.
    """
    context = {
        "title": "Конфигурации",
        "header": "Редактор конфигураций приборов",
        "tree_root": tree.configs_tree(),
        "initial": {"type": "config", "id": config_id} if config_id else None,
        "version": "2.1",
    }
    return render(request, "configuration_manager/configuration_manager_home.html", context)


@handle_errors
def get_config_api(request):
    result = get_config_details(request.GET.get("config_id"))
    return JsonResponse({"success": True, **result})


@handle_errors
def get_schema_api(request):
    """Поля модалки создания + справочники (кэшируется на клиенте)."""
    sources = get_sources()
    result = {"fields": create_fields(sources), "sources": sources}
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def create_config_api(request):
    result = crud.create_config(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def save_config_api(request):
    result = crud.save_config(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def delete_config_api(request):
    result = crud.delete_config(json_body(request))
    return JsonResponse({"success": True, **result})
"""HTTP-слой configuration_manager. Только парсинг и ответы."""

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from core_editor.http import handle_errors, json_body

from configuration_manager.services import config_service, selectors, sources, tree
from configuration_manager.services.profile import CONFIG_PROFILE


def configuration_manager_home(request):
    context = {
        "title": "Конфигурации",
        "header": "Редактор конфигураций приборов",
        "tree_root": tree.configs_tree(),
        "configs_data": selectors.configs_map(),
        "available_devices": sources.get_sources()["available_devices"],
        "form_fields": CONFIG_PROFILE.form_fields(),
        "version": "2.0",
    }
    return render(request, "configuration_manager/configuration_manager_home.html", context)


@handle_errors
@require_POST
def create_config(request):
    body = json_body(request)
    result = config_service.create(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def edit_config(request):
    body = json_body(request)
    result = config_service.update(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def delete_config(request):
    body = json_body(request)
    result = config_service.delete(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)
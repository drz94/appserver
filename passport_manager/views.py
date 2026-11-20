"""HTTP-слой passport_manager. Только маршрутизация и JSON-ответы."""

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from core_editor.http import handle_errors, json_body
from passport_manager.services import passport_service, selectors, tree


def passport_manager_home(request):
    """Главная страница редактора паспортов."""
    trees = tree.get_trees_data()
    context = {
        "title": "Паспорта",
        "header": "Редактор шаблонов паспортов",
        "devices_tree": trees["devices_tree"],
        "component_tree": trees["component_tree"],
        "version": "2.0",
    }
    return render(request, "passport_manager/passport_manager_home.html", context)


@handle_errors
def get_template_rows_api(request):
    device_id = request.GET.get("device_template_id")
    component_id = request.GET.get("component_template_id")
    result = selectors.get_template_details(device_id=device_id, component_id=component_id)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def save_template_api(request):
    body = json_body(request)
    result = passport_service.save_template(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def delete_template_api(request):
    body = json_body(request)
    result = passport_service.delete_template(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def create_object_api(request):
    body = json_body(request)
    result = passport_service.create_object(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
def get_schema_api(request):
    obj_type = request.GET.get("type")
    result = selectors.get_schema_for_type(obj_type)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)
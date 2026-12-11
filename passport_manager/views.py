"""HTTP-слой passport_manager. Только маршрутизация и JSON-ответы."""

from django.shortcuts import render
from django.views.decorators.http import require_POST
from django.http import FileResponse, JsonResponse, Http404
from passport_manager.services import crud, tree
from passport_manager.services.fields import get_schema_for_type
from passport_manager.services.card import get_template_details
from passport_manager.models import PassportAttachment
from core_editor.http import handle_errors, json_body
from core_editor import network 

def download_attachment_view(request, attachment_id: int):
    try:
        attachment = PassportAttachment.objects.get(id=attachment_id)
    except PassportAttachment.DoesNotExist:
        raise Http404("Вложение не найдено в базе данных")
    return network.serve_network_file(attachment.url)

def passport_manager_home(request, template_id=None, obj_type=None):
    """Главная страница редактора паспортов.

    template_id/obj_type приходят из прямой ссылки (/passports/device/12/) —
    JS по ним выберет изделие в дереве после загрузки страницы.
    """
    trees = tree.get_trees_data()
    context = {
        "title": "Паспорта",
        "header": "Редактор шаблонов паспортов",
        "devices_tree": trees["devices_tree"],
        "component_tree": trees["component_tree"],
        "initial": {"type": obj_type, "id": template_id} if template_id else None,
        "version": "2.0",
    }
    return render(request, "passport_manager/passport_manager_home.html", context)


@handle_errors
def get_template_rows_api(request):
    device_id = request.GET.get("device_template_id")
    component_id = request.GET.get("component_template_id")
    result = get_template_details(device_id=device_id, component_id=component_id)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def save_template_api(request):
    body = json_body(request)
    result = crud.save_template(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def delete_template_api(request):
    body = json_body(request)
    result = crud.delete_template(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
@require_POST
def create_object_api(request):
    body = json_body(request)
    result = crud.create_object(body)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)


@handle_errors
def get_schema_api(request):
    obj_type = request.GET.get("type")
    result = get_schema_for_type(obj_type)
    response_data = {"success": True}
    response_data.update(result)
    return JsonResponse(response_data)
    
@handle_errors
@require_POST
def check_attachment_url_api(request):
    result = network.check_attachment_path(json_body(request).get("url"))
    return JsonResponse({"success": True, **result})

@handle_errors
@require_POST
def browse_attachments_api(request):
    result = network.browse_network_dir(json_body(request).get("path"))
    return JsonResponse({"success": True, **result})
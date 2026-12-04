from django.http import FileResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core_editor.http import handle_errors, json_body
from production.services import attachments, production_service, selectors
from production.services.tree import get_trees_data, get_tree_leaves, search_production_trees


def production_home(request, instance_id=None, obj_type=None):
    trees = get_trees_data()
    context = {
        'title': 'Производство',
        'header': 'Журнал приборов',
        'devices_tree':    trees["devices_tree"],
        'component_tree':  trees["component_tree"],
        'initial': {"type": obj_type, "id": instance_id} if instance_id else None,
        'version':         "2.0",
    }
    return render(request, "production/production_home.html", context)

@handle_errors
@require_GET
def get_instance_api(request):
    data = selectors.get_instance_details(
        device_id=request.GET.get("device_id"),
        component_id=request.GET.get("component_id"),
    )
    return JsonResponse({"success": True, **data})


@handle_errors
@require_GET
def get_schema_api(request):
    data = selectors.get_schema_for_type(request.GET.get("type", ""))
    return JsonResponse({"success": True, **data})


@handle_errors
@require_POST
def create_instance_api(request):
    result = production_service.create_instance(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def save_instance_api(request):
    result = production_service.save_instance(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def complete_operation_api(request):
    result = production_service.save_completion(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def delete_instance_api(request):
    result = production_service.delete_instance(json_body(request))
    return JsonResponse({"success": True, **result})
    
@handle_errors
@require_GET
def tree_leaves_api(request):
    """Подгружает серийные номера для выбранной папки (шаблон + год)."""
    leaves = get_tree_leaves(
        obj_type=request.GET.get("obj_type", "device"),
        template_id=int(request.GET.get("template_id")),
        year=request.GET.get("year", ""),
    )
    return JsonResponse({"success": True, "leaves": leaves})


@handle_errors
@require_GET
def tree_search_api(request):
    """Возвращает отфильтрованные деревья по поисковому запросу."""
    trees = search_production_trees(request.GET.get("q", ""))
    return JsonResponse({"success": True, **trees})


def download_document_view(request, document_id: int):
    """Отдаёт файл дополнительного документа прибора с сетевого диска."""
    file_stream, content_type, disposition = attachments.get_document_stream(document_id)
    response = FileResponse(file_stream, content_type=content_type)
    response["Content-Disposition"] = disposition
    return response

    
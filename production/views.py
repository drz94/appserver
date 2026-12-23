from django.http import FileResponse, JsonResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core_editor.http import handle_errors, json_body
from core_editor import network
from production.models import DeviceDocument
from production.services import completion, crud, passport_sync
from production.services.fields import get_schema_for_type
from production.services.card import get_instance_details
from production.services.tree import (
    get_tree_leaves,
    get_trees_data,
    search_production_trees,
)


def production_home(request, instance_id=None, obj_type=None):
    trees = get_trees_data()
    context = {
        'title': 'Производство',
        'header': 'Журнал приборов',
        'devices_tree':   trees["devices_tree"],
        'component_tree': trees["component_tree"],
        'initial': {"type": obj_type, "id": instance_id} if instance_id else None,
        'version': "2.0",
    }
    return render(request, "production/production_home.html", context)


@handle_errors
@require_GET
def get_instance_api(request):
    data = get_instance_details(
        device_id=request.GET.get("device_id"),
        component_id=request.GET.get("component_id"),
    )
    return JsonResponse({"success": True, **data})


@handle_errors
@require_GET
def get_schema_api(request):
    data = get_schema_for_type(request.GET.get("type", ""))
    return JsonResponse({"success": True, **data})


@handle_errors
@require_POST
def create_instance_api(request):
    result = crud.create_instance(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def save_instance_api(request):
    result = crud.save_instance(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def complete_operation_api(request):
    result = completion.save_completion(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def update_passport_api(request):
    result = passport_sync.update_passport(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_POST
def delete_instance_api(request):
    result = crud.delete_instance(json_body(request))
    return JsonResponse({"success": True, **result})


@handle_errors
@require_GET
def tree_leaves_api(request):
    leaves = get_tree_leaves(
        obj_type=request.GET.get("obj_type", "device"),
        template_id=int(request.GET.get("template_id")),
        year=request.GET.get("year", ""),
    )
    return JsonResponse({"success": True, "leaves": leaves})


@handle_errors
@require_GET
def tree_search_api(request):
    trees = search_production_trees(request.GET.get("q", ""))
    return JsonResponse({"success": True, **trees})


def download_document_view(request, document_id: int):
    try:
        document = DeviceDocument.objects.get(id=document_id)
    except DeviceDocument.DoesNotExist:
        raise Http404("Документ не найден в базе данных")
    return network.serve_network_file(document.url)
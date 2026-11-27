from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core_editor.http import handle_errors, json_body
from production.services import production_service, selectors
from production.services.tree import get_trees_data


def production_home(request):
    trees = get_trees_data()
    context = {
        'title': 'Производство',
        'header': 'Журнал приборов',
        "devices_tree":    trees["devices_tree"],
        "component_tree":  trees["component_tree"],
        "version":         "2.0",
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
def delete_instance_api(request):
    result = production_service.delete_instance(json_body(request))
    return JsonResponse({"success": True, **result})


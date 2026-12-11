from django.shortcuts import render
from django.http import JsonResponse
from django.conf import settings as django_settings
from django.views.decorators.http import require_GET
from core_editor.exceptions import NotFoundError, ValidationError
from production.services.tree import (
    get_dashboard_trees_data,
    get_tree_leaves,
    search_dashboard_trees,
)
from passport_manager.constants import OPERATION_NAMES_FOR_PASSPORT
from production.services.cards import get_instance_cards, get_instance_preview


def index(request):
    data = {
        "title": "Главная",
        "header": "Главная",
        "version": "0.0",
        "operation_names": OPERATION_NAMES_FOR_PASSPORT,
        **get_dashboard_trees_data(),
    }
    return render(request, "main/index.html", data)

def settings_view(request):
    roots = [
        {"name": os.path.basename(os.path.normpath(r)) or r, "path": os.path.normpath(r)}
        for r in getattr(django_settings, "EDITOR_ALLOWED_ROOTS", ())
    ]
    return render(request, "main/settings.html", {
        "title": "Настройки",
        "header": "Настройки",
        "version": "2.0",
        "network_roots": roots,
    })


def help_view(request):
    return render(request, "main/help.html", {
        "title": "Справка",
        "header": "Справка",
        "version": "2.0",
    })
    
    
@require_GET
def production_tree_api(request):
    """Дерево главной страницы (Категория → Подкатегория → Год → Изделие)."""
    return JsonResponse({"success": True, **get_dashboard_trees_data()})


@require_GET
def production_tree_leaves_api(request):
    try:
        leaves = get_tree_leaves(
            obj_type=request.GET.get("obj_type", "device"),
            template_id=int(request.GET["template_id"]),
            year=request.GET.get("year", "none"),
        )
    except (KeyError, ValueError) as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)
    return JsonResponse({"success": True, "leaves": leaves})


@require_GET
def production_tree_search_api(request):
    return JsonResponse({
        "success": True,
        **search_dashboard_trees(request.GET.get("q", "")),
    })


@require_GET
def production_cards_api(request):
    """Карточки экземпляров шаблона за год (клик по shortname в дереве)."""
    try:
        data = get_instance_cards(
            obj_type=request.GET.get("obj_type", "device"),
            template_id=int(request.GET["template_id"]),
            year=request.GET.get("year", "none"),
            sort_by=request.GET.get("sort_by", "serial"),
        )
    except NotFoundError as e:
        return JsonResponse({"success": False, "error": str(e)}, status=404)
    except (ValidationError, KeyError, ValueError) as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)
    return JsonResponse({"success": True, **data})


@require_GET
def production_preview_api(request):
    try:
        data = get_instance_preview(
            device_id=request.GET.get("device_id"),
            component_id=request.GET.get("component_id"),
        )
    except NotFoundError as e:
        return JsonResponse({"success": False, "error": str(e)}, status=404)
    except ValidationError as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)
    return JsonResponse({"success": True, "card": data})

#в production клик по году подгружает листья в дерево;
#в main клик по short_name подгружает карточки в main_panel;

from typing import Any, Dict, List
from django.db.models import Count, Q
from django.db.models.functions import ExtractYear

from core_editor.tree import build_tree
from passport_manager.models import ComponentTemplate, DeviceTemplate
from production.models import ComponentInstance, DeviceInstance

def _build_short_name_tree(
    instance_model,
    template_model,
    obj_type: str,
    empty_message: str,
) -> Dict[str, Any]:
    """Строит дерево до short_name без годов и экземпляров."""
    counts = list(
        instance_model.objects
        .values("template_id")
        .annotate(total=Count("id"))
    )

    templates = template_model.objects.in_bulk(
        [row["template_id"] for row in counts]
    )

    # category -> subcategory -> список short_name-узлов
    grouped = {}

    for row in counts:
        template = templates.get(row["template_id"])
        if not template:
            continue

        category = template.get_category_display() or "Без категории"
        subcategory = (
            template.get_subcategory_display() or "Без подкатегории"
        )
        title = template.short_name or template.designation

        grouped.setdefault(category, {}).setdefault(
            subcategory, []
        ).append({
            "type": "lazy_branch",
            "title": title,
            "total": row["total"],
            "lazy_params": {
                "obj_type": obj_type,
                "template_id": template.id,
            },
        })

    if not grouped:
        return {
            "type": "branch",
            "children": [],
            "empty_message": empty_message,
        }

    category_nodes = []

    for category in sorted(grouped):
        subcategory_nodes = []

        for subcategory in sorted(grouped[category]):
            nodes = sorted(
                grouped[category][subcategory],
                key=lambda node: node["title"].lower(),
            )
            subcategory_nodes.append({
                "type": "branch",
                "title": subcategory,
                "children": nodes,
            })

        category_nodes.append({
            "type": "branch",
            "title": category,
            "children": subcategory_nodes,
        })

    return {
        "type": "branch",
        "children": category_nodes,
        "empty_message": empty_message,
    }

def get_home_trees() -> Dict[str, Any]:
    return {
        "devices_tree": _build_short_name_tree(
            DeviceInstance,
            DeviceTemplate,
            "device",
            "Приборы не созданы",
        ),
        "component_tree": _build_short_name_tree(
            ComponentInstance,
            ComponentTemplate,
            "component",
            "Компоненты не созданы",
        ),
    }
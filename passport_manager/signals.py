from django.db.models.signals import post_save
from django.dispatch import receiver

from .constants import CATEGORY_FROM_JSON
from .models import DeviceTemplate, ComponentTemplate


@receiver(post_save, sender=DeviceTemplate)
def sync_component_templates(sender, instance, **kwargs):
    spec = instance.components_spec or {}

    for raw_cat, comps in spec.items():
        category = CATEGORY_FROM_JSON.get(raw_cat)
        if not category:
            continue

        for comp_type, comp_info in comps.items():
            name      = comp_info.get("name") or comp_type
            name_full = comp_info.get("name_full", "")

            ComponentTemplate.objects.update_or_create(
                category=category,
                name=name,
                defaults={"name_full": name_full},
            )
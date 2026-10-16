from django.db.models.signals import post_save
from django.dispatch import receiver

from .constants import CATEGORY_FROM_JSON
from .models import DeviceTemplate, ComponentTemplate, PassportTemplate


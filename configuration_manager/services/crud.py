"""Бизнес-логика создания, сохранения и удаления конфигураций.

Тонкий оркестратор: поля — fields, таблицы и их хранение — tables,
появление записи и SSP — factory, заголовки — ui, тексты ошибок —
errors_messages, дерево — tree.
"""
from typing import Any, Dict

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError

from configuration_manager.models import DeviceCalculationConfig
from configuration_manager.services import errors_messages as MSG
from configuration_manager.services import factory, fields, tables
from configuration_manager.services.tree import configs_tree
from configuration_manager.services.ui import panel_title
from passport_manager.models import DeviceTemplate


def _get_config(config_id: Any) -> DeviceCalculationConfig:
    try:
        return (
            DeviceCalculationConfig.objects
            .select_related("device_template")
            .get(id=config_id)
        )
    except DeviceCalculationConfig.DoesNotExist:
        raise NotFoundError(MSG.config_not_found(config_id))


def create_config(body: Dict[str, Any]) -> Dict[str, Any]:
    """body = {"values": {"device_template_id", "name"}}."""
    values = body.get("values")
    values = values if isinstance(values, dict) else {}
    device_id = values.get("device_template_id")
    name = str(values.get("name") or "").strip()
    if not device_id or not name:
        raise ValidationError(MSG.CREATE_REQUIRED)

    try:
        device = DeviceTemplate.objects.get(id=device_id)
    except DeviceTemplate.DoesNotExist:
        raise NotFoundError(MSG.device_not_found(device_id))

    if DeviceCalculationConfig.objects.filter(device_template=device, name=name).exists():
        raise ConflictError(MSG.name_exists(name))

    try:
        with transaction.atomic():
            cfg = factory.create_config(device, name)
    except IntegrityError as exc:
        raise ConflictError(MSG.name_exists(name)) from exc

    return {"object_id": cfg.id, "trees": configs_tree()}


def save_config(body: Dict[str, Any]) -> Dict[str, Any]:
    """body = {"object_id", "values", "tables"}."""
    config_id = body.get("object_id")
    if not config_id:
        raise ValidationError(MSG.BAD_REQUEST)
    values = body.get("values")
    values = values if isinstance(values, dict) else {}
    tables_payload = body.get("tables")
    tables_payload = tables_payload if isinstance(tables_payload, dict) else {}

    name = str(values.get("ConfigName") or "").strip()
    if not name:
        raise ValidationError(MSG.NAME_REQUIRED)

    try:
        with transaction.atomic():
            cfg = _get_config(config_id)
            settings = fields.apply_settings(cfg, values)
            updated_tables = tables.save_config_tables(cfg, settings, tables_payload)
            cfg.name = name
            cfg.settings = settings
            cfg.save()
    except IntegrityError as exc:
        raise ConflictError(MSG.name_exists(name)) from exc

    return {
        "panel_title": panel_title(cfg),
        "values": tables.strip_settings_tables(fields.serialize(cfg)),
        "tables": updated_tables,
        "trees": configs_tree(),
    }


def delete_config(body: Dict[str, Any]) -> Dict[str, Any]:
    """Удаляет конфигурацию. Прибор и его SSP не трогаем — SSP общий."""
    config_id = body.get("object_id")
    if not config_id:
        raise ValidationError(MSG.NO_OBJECT)
    with transaction.atomic():
        cfg = _get_config(config_id)
        cfg.delete()
    return {"trees": configs_tree()}
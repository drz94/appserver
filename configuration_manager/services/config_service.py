"""Бизнес-логика конфигураций. Не знает про HTTP."""

from typing import Any, Dict

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from configuration_manager.models import DeviceCalculationConfig
from passport_manager.models import DeviceTemplate
from configuration_manager.services.profile import CONFIG_PROFILE, default_for
from configuration_manager.services.tree import configs_tree


def create(body: Dict[str, Any]) -> Dict[str, Any]:
    """Создаёт конфигурацию. body = {"values": {"device_template_id", "name"}}."""
    values = body.get("values")
    if not isinstance(values, dict):
        values = {}

    device_id = values.get("device_template_id")
    raw_name = values.get("name")
    if raw_name is not None:
        name = str(raw_name).strip()
    else:
        name = ""

    if not device_id or not name:
        raise ValidationError("Выберите прибор и укажите название")

    try:
        device = DeviceTemplate.objects.get(id=device_id)
    except DeviceTemplate.DoesNotExist:
        raise NotFoundError(f"Прибор с ID {device_id} не найден")

    exists = DeviceCalculationConfig.objects.filter(
        device_template=device,
        name=name,
    ).exists()
    if exists:
        raise ConflictError(f"Конфигурация «{name}» у этого прибора уже есть")

    try:
        with transaction.atomic():
            cfg = DeviceCalculationConfig.objects.create(
                device_template=device,
                name=name,
                settings=CONFIG_PROFILE.default_settings(device),
            )
    except IntegrityError as exc:
        raise ConflictError("Нарушена уникальность конфигурации") from exc

    return {
        "object_id": cfg.id,
        "config_data": CONFIG_PROFILE.serialize(cfg),
        "trees": configs_tree(),
    }


def update(body: Dict[str, Any]) -> Dict[str, Any]:
    """Обновляет settings конфигурации. body = {"config_id", "device_data"}."""
    config_id = body.get("config_id")
    if not config_id:
        raise ValidationError("Не передан ID конфигурации")

    raw_data = body.get("device_data")
    if isinstance(raw_data, dict):
        new_settings = dict(raw_data)
    else:
        new_settings = {}

    try:
        cfg = (
            DeviceCalculationConfig.objects
            .select_related("device_template")
            .get(id=config_id)
        )
    except DeviceCalculationConfig.DoesNotExist:
        raise NotFoundError(f"Конфигурация с ID {config_id} не найдена")

    raw_name = new_settings.pop("ConfigName", None)
    if raw_name is not None and str(raw_name).strip() != "":
        new_name = str(raw_name).strip()
    else:
        new_name = cfg.name

    new_settings["DevType"] = cfg.device_template.designation

    cfg.settings = _validate_settings(new_settings)
    cfg.name = new_name
    cfg.save()

    return {"trees": configs_tree()}


def delete(body: Dict[str, Any]) -> Dict[str, Any]:
    """Удаляет конфигурацию (шаблон прибора остаётся)."""
    config_id = body.get("config_id")
    if not config_id:
        raise ValidationError("Не передан ID конфигурации")

    deleted, _ = DeviceCalculationConfig.objects.filter(id=config_id).delete()
    if not deleted:
        raise NotFoundError(f"Конфигурация с ID {config_id} не найдена")

    return {"trees": configs_tree()}


def _validate_settings(settings: Dict[str, Any]) -> Dict[str, Any]:
    """Оставляет только ключи из схемы и подставляет дефолты вместо None."""
    props = CONFIG_PROFILE.properties()
    result: Dict[str, Any] = {}

    for key, spec in props.items():
        if key == "ConfigName":
            continue
        value = settings.get(key)
        if value is None:
            result[key] = default_for(spec)
            continue
        result[key] = value

    return result
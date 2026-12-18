"""Создание и обслуживание служебных сущностей конфигураций.

Аналог production/services/factory.py: всё, что касается появления
конфигурации и её «шапки», живёт здесь, а не в CRUD-оркестраторе.
SSP (DeviceSspConfig) — один на прибор, общий для всех его конфигураций.
"""
from typing import Any

from configuration_manager.models import DeviceCalculationConfig, DeviceSspConfig
from configuration_manager.services import fields


def get_or_create_ssp(device: Any) -> DeviceSspConfig:
    """SSP-пакет прибора или новый пустой.

    Страховка для приборов, созданных до появления конфигураций.
    """
    ssp, _ = DeviceSspConfig.objects.get_or_create(
        device_template=device, defaults={"packet": []},
    )
    return ssp


def create_config(device: Any, name: str) -> DeviceCalculationConfig:
    """Конфигурация с дефолтными settings + гарантированный SSP прибора."""
    cfg = DeviceCalculationConfig.objects.create(
        device_template=device,
        name=name,
        settings=fields.default_settings(device),
    )
    get_or_create_ssp(device)
    return cfg
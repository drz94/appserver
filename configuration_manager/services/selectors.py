"""Чтение для страницы: configs_map для быстрого открытия в JS."""

from configuration_manager.models import DeviceCalculationConfig
from configuration_manager.services.profile import CONFIG_PROFILE


def configs_map() -> dict:
    """{cfg.id: settings + DevType + ConfigName}."""
    result = {}
    for cfg in (
        DeviceCalculationConfig.objects
        .select_related("device_template")
    ):
        result[cfg.id] = CONFIG_PROFILE.serialize(cfg)
    return result
"""Полная карточка конфигурации: поля, значения, таблицы (только чтение)."""
from typing import Any, Dict

from core_editor.exceptions import NotFoundError, ValidationError
from core_editor.tables import enrich_table_schemas
from core_editor.utils import as_int

from configuration_manager.models import DeviceCalculationConfig
from configuration_manager.services import errors_messages as MSG
from configuration_manager.services import tables
from configuration_manager.services.fields import SCHEMA_BUILDERS, enrich_fields, serialize
from configuration_manager.services.sources import get_sources
from configuration_manager.services.ui import panel_title
from configuration_manager.table_schema import configuration_tables_schema


def get_config_details(config_id: Any = None) -> Dict[str, Any]:
    cid = as_int(config_id)
    if not cid:
        raise ValidationError(MSG.BAD_REQUEST)
    try:
        cfg = (
            DeviceCalculationConfig.objects
            .select_related("device_template")
            .get(id=cid)
        )
    except DeviceCalculationConfig.DoesNotExist:
        raise NotFoundError(MSG.config_not_found(config_id))

    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS["config"](), sources)

    return {
        "object_type": "config",
        "object_id": cfg.id,
        "device_id": cfg.device_template_id,
        "panel_title": panel_title(cfg),
        "fields": fields,
        "values": tables.strip_settings_tables(serialize(cfg)),
        "tables": tables.extract_config_tables(cfg),
        "table_schemas": enrich_table_schemas(configuration_tables_schema(), sources),
        "sources": sources,
    }
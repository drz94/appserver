"""Схемы полей карточки конфигурации и модалки создания. Замена profile.py.

Специфика хранения: ConfigName живёт в cfg.name, DevType вычисляется из
прибора, остальные поля — в cfg.settings (JSON). Поэтому вместо
core_editor.schema.apply_fields здесь свой apply_settings: он приводит
значения формы к валидному словарю settings.
Табличные ключи из settings убирает services/tables.py.
"""
from typing import Any, Dict, List

from core_editor.exceptions import ValidationError
from core_editor.utils import as_number_str, clean_str

from configuration_manager.form_schema import config_meta_fields
from configuration_manager.models import DeviceCalculationConfig
from configuration_manager.services import errors_messages as MSG
from configuration_manager.services.sources import get_sources

SCHEMA_BUILDERS = {"config": config_meta_fields}

# Не входят в settings: имя — в модели, децимальный номер — вычисляется
SETTINGS_EXCLUDED = ("DevType", "ConfigName")


def _name_max_length() -> int:
    return DeviceCalculationConfig._meta.get_field("name").max_length or 100


def enrich_fields(fields_schema: List[Dict[str, Any]],
                  sources: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Подставляет options из справочников и ограничения из модели."""
    enriched: List[Dict[str, Any]] = []
    for raw_field in fields_schema:
        field = dict(raw_field)
        source_key = field.get("source")
        if source_key and source_key in sources:
            field["options"] = sources[source_key]
        if field["key"] == "ConfigName":
            field.setdefault("maxLength", _name_max_length())
        enriched.append(field)
    return enriched


def get_schema_for_type(obj_type: str) -> Dict[str, Any]:
    """Поля карточки + пустые значения + справочники (для card/get-schema)."""
    if obj_type not in SCHEMA_BUILDERS:
        raise ValidationError(MSG.BAD_OBJECT_TYPE)
    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    return {
        "fields": fields,
        "values": {f["key"]: "" for f in fields},
        "sources": sources,
    }


def create_fields(sources: Dict[str, Any] = None) -> List[Dict[str, Any]]:
    """Поля модалки создания: прибор + название. Остальное — дефолты."""
    sources = sources if sources is not None else get_sources()
    return [
        {
            "key": "device_template_id",
            "title": "Прибор",
            "type": "fk",
            "required": True,
            "source": "available_devices",
            "options": sources.get("available_devices", []),
        },
        {
            "key": "name",
            "title": "Название конфигурации",
            "type": "text",
            "required": True,
            "placeholder": "Угол",
            "maxLength": _name_max_length(),
        },
    ]


def default_for(field: Dict[str, Any]) -> Any:
    """Дефолтное значение по описанию поля."""
    if "default" in field:
        return field["default"]
    if field.get("type") == "dynamic_array":
        return []
    if field.get("options"):
        return field["options"][0]
    return ""


def _clean_array_items(field: Dict[str, Any], items: List[Any]) -> List[str]:
    """Элементы dynamic_array → строки; valueType=number проверяет и
    нормализует каждое непустое значение (пустое остаётся «»)."""
    is_num = field.get("valueType") == "number"
    title = field.get("title", field["key"])
    out: List[str] = []
    for idx, raw in enumerate(items, 1):
        s = clean_str(raw)
        if is_num and s:
            norm = as_number_str(s)
            if norm is None:
                raise ValidationError(MSG.bad_number_item(title, idx, s))
            s = norm
        out.append(s)
    return out


def _fit_arrays(settings: Dict[str, Any],
                fields: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Длина массивов МК строго равна числу осей (controlled_by)."""
    controllers = {f["id"]: settings.get(f["key"]) for f in fields if "id" in f}
    for field in fields:
        ctrl = field.get("controlled_by")
        if field.get("type") != "dynamic_array" or ctrl not in controllers:
            continue
        try:
            count = max(int(controllers[ctrl]), 0)
        except (TypeError, ValueError):
            count = 0
        current = settings.get(field["key"])
        current = current if isinstance(current, list) else []
        head = [("" if v is None else str(v)) for v in current[:count]]
        settings[field["key"]] = head + [""] * max(count - len(head), 0)
    return settings


def default_settings(device: Any) -> Dict[str, Any]:
    """settings новой конфигурации: дефолты схемы + DevType прибора."""
    fields = config_meta_fields()
    result: Dict[str, Any] = {}
    for field in fields:
        key = field["key"]
        if key == "ConfigName":
            continue
        result[key] = device.designation if key == "DevType" else default_for(field)
    return _fit_arrays(result, fields)


def serialize(cfg: Any) -> Dict[str, Any]:
    """settings + вычисляемые поля. Табличные ключи убирает tables.strip_settings_tables."""
    data = dict(cfg.settings or {})
    data["DevType"] = cfg.device_template.designation
    data["ConfigName"] = cfg.name
    return data


def _coerce_radio(field: Dict[str, Any], value: Any) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        num = int(default_for(field))
    options = [int(o) for o in field.get("options", [])]
    if options and num not in options:
        raise ValidationError(MSG.bad_option_value(field.get("title", field["key"]), value))
    return num


def apply_settings(cfg: Any, values: Dict[str, Any]) -> Dict[str, Any]:
    """Значения формы → валидный settings (сервер — источник истины).

    Оставляет только ключи схемы, приводит типы, выравнивает массивы МК.
    standard_packet добавляет tables.save_config_tables перед сохранением.
    """
    fields = config_meta_fields()
    result: Dict[str, Any] = {}
    for field in fields:
        key = field["key"]
        if key in SETTINGS_EXCLUDED:
            continue
        value = values.get(key)
        ftype = field.get("type")
        if ftype == "radio":
            value = _coerce_radio(field, value)
        elif ftype == "dynamic_array":
            value = _clean_array_items(field, value if isinstance(value, list) else [])
        else:
            value = default_for(field) if value is None else str(value)
        result[key] = value

    result = _fit_arrays(result, fields)
    result["DevType"] = cfg.device_template.designation
    return result
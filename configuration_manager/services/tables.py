"""Таблицы конфигурации: чтение, запись, нормализация строк.

Единственный модуль, который знает, где что лежит:
  * standard_packet — внутри cfg.settings (уникален для конфигурации);
  * ssp_packet      — DeviceSspConfig.packet (общий для всех конфигураций прибора).
core_editor.tables рассчитан на related-модели, поэтому здесь своя
нормализация: дефолты, required, целые и числа с min/max, проверка
select-опций, простановка id и отбрасывание пустых строк.

Типы колонок: valueType="integer" | valueType="number" (виджет — text),
либо устаревший type="int". Числа хранятся строкой в нормализованном виде
('1E-4' остаётся '1E-4', '1,5' → '1.5').
"""
from typing import Any, Dict, List

from core_editor.exceptions import ValidationError
from core_editor.utils import as_number_str

from configuration_manager.models import DeviceSspConfig
from configuration_manager.services import errors_messages as MSG
from configuration_manager.table_schema import configuration_tables_schema

SSP_KEY = "ssp_packet"
STANDARD_KEY = "standard_packet"

# Таблицы, физически лежащие в cfg.settings — не должны попадать в values формы
SETTINGS_TABLE_KEYS = (STANDARD_KEY,)


def schemas_by_key() -> Dict[str, Dict[str, Any]]:
    """Схемы таблиц по ключу — для нормализации строк."""
    return {spec["key"]: spec for spec in configuration_tables_schema()}


def strip_settings_tables(values: Dict[str, Any]) -> Dict[str, Any]:
    """Значения формы без табличных ключей."""
    return {k: v for k, v in (values or {}).items() if k not in SETTINGS_TABLE_KEYS}


def _rows(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    return [dict(row) for row in raw if isinstance(row, dict)]


def extract_config_tables(cfg: Any) -> Dict[str, List[Dict[str, Any]]]:
    """Обе таблицы конфигурации для карточки (только чтение)."""
    settings = cfg.settings or {}
    ssp = DeviceSspConfig.objects.filter(device_template=cfg.device_template).first()
    return {
        SSP_KEY: _rows(ssp.packet if ssp else []),
        STANDARD_KEY: _rows(settings.get(STANDARD_KEY)),
    }


def save_config_tables(cfg: Any, settings: Dict[str, Any],
                       tables_payload: Any) -> Dict[str, List[Dict[str, Any]]]:
    """Пишет таблицы и возвращает их в нормализованном виде.

    standard кладёт в переданный settings — сам cfg сохранит crud одним save().
    SSP пишет в модель прибора (создаёт при первом обращении).
    """
    schemas = schemas_by_key()
    payload = tables_payload if isinstance(tables_payload, dict) else {}

    standard_rows = normalize_rows(payload.get(STANDARD_KEY), schemas[STANDARD_KEY])
    settings[STANDARD_KEY] = standard_rows

    ssp_rows = normalize_rows(payload.get(SSP_KEY), schemas[SSP_KEY])
    ssp, _ = DeviceSspConfig.objects.get_or_create(
        device_template=cfg.device_template, defaults={"packet": []},
    )
    if ssp.packet != ssp_rows:
        ssp.packet = ssp_rows
        ssp.save(update_fields=["packet"])

    return {SSP_KEY: ssp_rows, STANDARD_KEY: standard_rows}


def _option_keys(column: Dict[str, Any]) -> List[Any]:
    """Допустимые ключи select-колонки.

    Поддержаны все три формата: {"value", "label"} (фронт и sources),
    пара (key, label) (Django choices) и голый скаляр.
    """
    keys: List[Any] = []
    for opt in column.get("options", []):
        if isinstance(opt, dict):
            keys.append(opt.get("value"))
        elif isinstance(opt, (list, tuple)):
            keys.append(opt[0] if opt else None)
        else:
            keys.append(opt)
    return keys


def _is_empty_row(row: Dict[str, Any], columns: List[Dict[str, Any]]) -> bool:
    """Строка-заготовка: все ячейки пусты — не сохраняем."""
    for col in columns:
        value = row.get(col["key"])
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return False
    return True


def _is_integer(col: Dict[str, Any]) -> bool:
    return col.get("type") == "int" or col.get("valueType") == "integer"


def _is_number(col: Dict[str, Any]) -> bool:
    return col.get("type") == "number" or col.get("valueType") == "number"


def _to_int(value: Any, table: str, column: str, row_no: int) -> Any:
    if value is None or value == "":
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError(MSG.bad_int(table, column, row_no))


def _positive_id(value: Any) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        return 0
    return num if num > 0 else 0


def _clean_cell(col: Dict[str, Any], value: Any,
                table: str, row_no: int) -> Any:
    label = col.get("title", col["key"])
    if value is None or (isinstance(value, str) and not value.strip()):
        value = col.get("default")

    if _is_integer(col):
        value = _to_int(value, table, label, row_no)
        if value is not None:
            if "min" in col:
                value = max(value, col["min"])
            if "max" in col:
                value = min(value, col["max"])
    elif _is_number(col):
        if value is not None and value != "":
            norm = as_number_str(value)
            if norm is None:
                raise ValidationError(MSG.bad_number(table, label, row_no))
            value = norm
        else:
            value = ""
    elif col.get("type") == "select":
        if value is not None and value not in _option_keys(col):
            raise ValidationError(MSG.bad_option(table, label, row_no, value))
    else:
        value = "" if value is None else str(value).strip()

    if col.get("required") and (value is None or value == ""):
        raise ValidationError(MSG.required_cell(table, label, row_no))
    return value


def normalize_rows(rows: Any, schema: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Приводит строки таблицы к схеме: типы, дефолты, required, id."""
    rows = rows if isinstance(rows, list) else []
    columns = schema.get("columns", [])
    table = schema.get("title", "")
    result: List[Dict[str, Any]] = []
    next_id = 1

    for row_no, row in enumerate(rows, 1):
        if not isinstance(row, dict) or _is_empty_row(row, columns):
            continue
        clean = {
            col["key"]: _clean_cell(col, row.get(col["key"]), table, row_no)
            for col in columns
        }
        row_id = _positive_id(row.get("id")) or next_id
        clean["id"] = row_id
        next_id = max(next_id, row_id) + 1
        result.append(clean)

    return result
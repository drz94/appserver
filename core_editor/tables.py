"""Работа с декларативной схемой дочерних таблиц."""

from typing import Any, Dict, List, Optional
from django.db.models.fields import NOT_PROVIDED
from .rows import replace_rows


def col_from_field(
    model: Any,
    field_name: str,
    width: str,
    col_type: str = "text",
    **extra: Any,
) -> Dict[str, Any]:
    """Строит описание колонки из поля Django-модели."""
    field = model._meta.get_field(field_name)

    default_val: Any = ""
    if field.default is not NOT_PROVIDED and not callable(field.default):
        default_val = field.default

    col: Dict[str, Any] = {
        "key": field_name,
        "title": str(field.verbose_name),
        "width": width,
        "type": col_type,
        "default": default_val,
    }
    max_len = getattr(field, "max_length", None)
    if max_len:
        col["maxLength"] = max_len
    col.update(extra)
    return col


def enrich_table_schemas(
    tables_spec: List[Dict[str, Any]],
    sources: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Превращает декларацию таблиц в словарь схем и UI-настроек для фронта."""
    sources = sources or {}
    result: Dict[str, Dict[str, Any]] = {}

    for spec in tables_spec:
        cols: List[Dict[str, Any]] = []
        for raw_col in spec["columns"]:
            col = dict(raw_col)
            source_key = col.pop("source", None)
            if source_key and source_key in sources and "options" not in col:
                col["options"] = sources[source_key]
            cols.append(col)

        result[spec["key"]] = {
            "title": spec["title"],
            "columns": cols,
            "ui": spec.get("ui", {}),
        }
    return result


def _data_keys(spec: Dict[str, Any]) -> List[str]:
    """Возвращает ключи колонок, которые хранятся в БД (исключая виртуальный 'order')."""
    return [
        c["key"]
        for c in spec["columns"]
        if not (c["key"] == "order" and c.get("type") == "order")
    ]


def extract_tables(
    parent: Any,
    tables_spec: List[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Читает все дочерние таблицы родителя по декларативной схеме."""
    tables_data: Dict[str, List[Dict[str, Any]]] = {}

    for spec in tables_spec:
        key = spec["key"]
        if parent is None:
            tables_data[key] = []
            continue

        keys = _data_keys(spec)
        order_by = spec.get("order_by", ("id",))
        qs = getattr(parent, spec["related_name"]).all().order_by(*order_by)

        rows: List[Dict[str, Any]] = []
        for obj in qs:
            item: Dict[str, Any] = {"id": obj.id}
            for k in keys:
                item[k] = getattr(obj, k, "")
            rows.append(item)
        tables_data[key] = rows

    return tables_data


def save_tables(
    parent: Any,
    tables_payload: Dict[str, Any],
    tables_spec: List[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Нормализует и сохраняет все таблицы из tables_payload. Возвращает актуальные строки с ID."""
    tables_payload = tables_payload or {}

    for spec in tables_spec:
        t_key = spec["key"]
        # Если таблица не передана в запросе — не трогаем её в БД
        if t_key not in tables_payload:
            continue

        raw_rows = tables_payload.get(t_key)
        if not isinstance(raw_rows, list):
            raw_rows = []

        data_keys = _data_keys(spec)
        skip_empty_key = spec.get("skip_if_empty")
        prepared: List[Dict[str, Any]] = []

        for idx, raw_row in enumerate(raw_rows, start=1):
            if not isinstance(raw_row, dict):
                continue

            if skip_empty_key and not str(raw_row.get(skip_empty_key) or "").strip():
                continue

            row_dict: Dict[str, Any] = {}
            for col in spec["columns"]:
                c_key = col["key"]
                if c_key not in data_keys:
                    continue

                val = raw_row.get(c_key)
                if isinstance(val, bool):
                    row_dict[c_key] = val
                elif val is not None and str(val).strip() != "":
                    row_dict[c_key] = str(val).strip()
                elif c_key == "order":
                    row_dict[c_key] = str(idx)
                else:
                    row_dict[c_key] = col.get("default", "")

            prepared.append(row_dict)

        replace_rows(
            parent=parent,
            rows_data=prepared,
            row_model=spec["model"],
            row_fields=data_keys,
            template_fk=spec.get("template_fk", "template"),
            require_keys=spec.get("require_keys", ()),
        )

    return extract_tables(parent, tables_spec)
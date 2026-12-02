"""Работа с декларативной схемой полей."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from .exceptions import ValidationError

NULLABLE_TYPES = {"integer", "date", "fk"}


def cast_value(field: Dict[str, Any], raw: Any) -> Any:
    """Приводит значение с фронта к типу поля из схемы."""
    ftype = field.get("type", "text")

    if raw == "" or raw is None:
        if ftype in NULLABLE_TYPES:
            return None
        return ""

    if ftype in ("integer", "fk"):
        try:
            return int(raw)
        except (TypeError, ValueError) as exc:
            title = field.get("title", field["key"])
            raise ValidationError(f"Поле {title}: ожидается число") from exc

    if ftype == "date":
        try:
            return datetime.strptime(str(raw), "%Y-%m-%d").date()
        except ValueError as exc:
            title = field.get("title", field["key"])
            raise ValidationError(f"Поле {title}: ожидается дата ГГГГ-ММ-ДД") from exc

    return str(raw).strip()


# Ключи полей-дат, которым запрещено будущее значение.
# Поле может выйти из-под правила флагом "allow_future": True в схеме.
DATE_NO_FUTURE_KEYS = ("created_at", "updated_at")


def apply_date_limits(
    fields: List[Dict[str, Any]],
    no_future_keys = DATE_NO_FUTURE_KEYS,
) -> List[Dict[str, Any]]:
    """Проставляет полям-датам из no_future_keys max=today (для input[type=date]).

    Единый источник правила «дата не в будущем» для схем обоих приложений.
    Поле с явным "max" или флагом "allow_future": True не трогаем.
    """
    today = date.today().isoformat()
    for field in fields:
        if field.get("type") != "date":
            continue
        if field.get("allow_future"):
            continue
        if field.get("key") in no_future_keys and "max" not in field:
            field["max"] = today
    return fields


def assert_no_future_dates(
    values: Dict[str, Any],
    fields: List[Dict[str, Any]],
    no_future_keys = DATE_NO_FUTURE_KEYS,
) -> None:
    """Серверная проверка: даты из no_future_keys не позже сегодняшней.

    Вызывать при создании и сохранении объектов — работает даже при обходе
    страницы через API. Прошлые даты разрешены (ввод задним числом).
    """
    today = date.today()
    for field in fields:
        key = field.get("key")
        if key not in no_future_keys or field.get("allow_future"):
            continue
        raw = values.get(key)
        if not raw:
            continue
        title = field.get("title", key)
        try:
            day = date.fromisoformat(str(raw)[:10])
        except ValueError as exc:
            raise ValidationError(f"Некорректное значение поля «{title}»") from exc
        if day > today:
            raise ValidationError(f"{title} не может быть в будущем")


def extract_values(
    fields: List[Dict[str, Any]],
    obj: Any,
    related_obj: Any = None,
    related_target: Optional[str] = None,
) -> Dict[str, Any]:
    """Собирает {key: value} из модели(ей) по схеме."""
    values: Dict[str, Any] = {}

    for field in fields:
        key = field["key"]
        target = field.get("target")

        if related_target is not None:
            if target == related_target:
                source = related_obj
            else:
                source = obj
        elif related_obj is not None and target not in (None, "self"):
            source = related_obj
        else:
            source = obj

        if source is not None:
            val = getattr(source, key, None)
        else:
            val = None

        if field.get("type") == "date" and val is not None:
            if hasattr(val, "strftime"):
                val = val.strftime("%Y-%m-%d")

        values[key] = val

    return values


def validate_required(fields: List[Dict[str, Any]], values: Dict[str, Any]) -> None:
    """Кидает ValidationError, если обязательное поле пустое."""
    for field in fields:
        if not field.get("required"):
            continue

        key = field["key"]
        val = values.get(key)
        if val == "" or val is None:
            title = field.get("title", key)
            raise ValidationError(f"Не заполнено обязательное поле: {title}")


def validate_max_length(field: Dict[str, Any], value: Any, row_num: Optional[int] = None) -> None:
    """Проверяет maxLength из схемы поля. Кидает ValidationError."""
    max_len = field.get("maxLength")
    if not max_len or value is None:
        return

    text = str(value)
    if len(text) > max_len:
        title = field.get("title", field["key"])
        if row_num:
            raise ValidationError(f"Строка {row_num}: поле {title} превышает {max_len} символов")
        raise ValidationError(f"Поле «{title}» превышает {max_len} символов")


def apply_fields(target: Any, values: Dict[str, Any], fields: List[Dict[str, Any]]) -> None:
    """Записывает значения в атрибуты объекта target по схеме (без сохранения в БД)."""
    for field in fields:
        key = field["key"]
        if key not in values:
            continue
        if field.get("target") != "self":
            continue
        casted = cast_value(field, values[key])
        validate_max_length(field, casted)
        setattr(target, key, casted)
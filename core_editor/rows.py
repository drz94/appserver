"""Общие операции записи строк-таблиц."""

from typing import Any, Dict, Iterable, List, Tuple

from .exceptions import ValidationError


def replace_rows(
    parent,
    rows_data,
    row_model,
    row_fields,
    template_fk="template",
    related_name="rows",
    require_keys=(),
):
    """Удаляет старые строки parent и создаёт новые из rows_data.

    Параметры:
        parent       — родительский объект (PassportTemplate и т.п.)
        rows_data    — список dict-ов с ключами из row_fields
        row_model    — класс модели строки (PassportTemplateRow)
        row_fields   — какие ключи копировать из dict-а в модель
        template_fk  — имя FK-поля на родителя (по умолчанию "template")
        related_name — related_name этого FK (по умолчанию "rows").
                       Должен совпадать с related_name в модели, иначе
                       getattr(parent, related_name) упадёт.
        require_keys — ключи, которые обязательно должны быть непустыми

    Возвращает созданные объекты (после bulk_create).
    Вызывать внутри transaction.atomic().
    """
    rows_data = list(rows_data or [])

    # 1. Валидация обязательных полей с указанием номера строки
    for idx, row in enumerate(rows_data, start=1):
        for key in require_keys:
            if not str(row.get(key) or "").strip():
                raise ValidationError(
                    f"В строке {idx} не заполнено поле «{key}»"
                )

    # 2. Собираем объекты
    objects = []
    for row in rows_data:
        kwargs = {template_fk: parent}
        for field in row_fields:
            kwargs[field] = row.get(field, "")
        objects.append(row_model(**kwargs))

    # 3. Заменяем: чистим через related_name, создаём bulk_create
    related_name = row_model._meta.get_field(template_fk).remote_field.get_accessor_name()
    getattr(parent, related_name).all().delete()
    row_model.objects.bulk_create(objects)
    return objects


def _related_name(row_model: Any, fk_name: str) -> str:
    """Возвращает имя обратного менеджера FK-поля (related_name или model_set)."""
    try:
        field = row_model._meta.get_field(fk_name)
        accessor = field.get_accessor_name()
        if accessor:
            return accessor
    except Exception:
        pass
    return f"{row_model._meta.model_name}_set"
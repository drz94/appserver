"""Создание и обслуживание рабочего паспорта экземпляра.

Единый источник правды по паспорту:
- появление паспорта и его шапка (init / get_or_create / sync_header);
- устарел ли паспорт относительно шаблона (passport_is_outdated);
- пересборка по актуальному шаблону (rebuild_passport_from_template);
- требование БТК и заполнение completion в ответе (stamp_passport_tables).

Импортируется из crud, card, tables и signals. Сам модуль НЕ импортирует
card / crud / tables — поэтому цикл импортов структурно невозможен.
"""
from typing import Any, Dict, Iterable, List, Optional

from django.db import transaction

from core_editor.exceptions import ValidationError
from production.models import Passport, PassportExtraField, PassportRow
from production.services.ui import passport_title

NO_PASSPORT_TEMPLATE = "У типа изделия не задан шаблон паспорта — обновлять нечего."

# По каким полям строка шаблона и строка паспорта считаются «той же операцией»:
# только у совпавших сохраняются отметки о выполнении.
MATCH_FIELDS = ("order", "operation")

# Структура паспорта. Любое расхождение с шаблоном = паспорт устарел, даже если
# редактор шаблона не поднял PassportTemplate.version.
STRUCTURE_FIELDS = (
    "order", "operation", "content", "norm", "responsible_role", "btk_required",
)

# Отметки о выполнении строки. У совпавших при пересборке операций они
# остаются на месте (строка правится in-place), у новых — значения по умолчанию.
COMPLETION_FIELDS = (
    "actual", "is_ok", "executor_id", "executor_date",
    "btk_id", "btk_date", "btk_actual", "btk_is_ok",
)

# Поля строки паспорта, которые читает stamp_passport_tables:
# ключ + btk_required + роль и все поля completion.
ROW_FIELDS = ("id", "btk_required", "responsible_role") + COMPLETION_FIELDS


# ---------------------------------------------------------------------------
# Внутреннее
# ---------------------------------------------------------------------------
def _template_of(obj: Any):
    """Шаблон паспорта типа изделия (может быть None — OneToOne SET_NULL)."""
    return getattr(getattr(obj, "template", None), "passport_template", None)


def _iso(value: Any) -> Optional[str]:
    if not value:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _match_key(order: Any, operation: Any) -> tuple:
    return (str(order or "").strip(), str(operation or "").strip())


def _structure_signature(rows: Iterable[tuple]) -> tuple:
    """Нормализованный снимок структуры: пробелы в «№ п/п» не должны шуметь."""
    return tuple(
        (
            str(order or "").strip(),
            str(operation or "").strip(),
            str(content or "").strip(),
            str(norm or "").strip(),
            str(role or "").strip(),
            bool(btk),
        )
        for order, operation, content, norm, role, btk in rows
    )


def _extra_signature(fields: Iterable[str]) -> tuple:
    return tuple(str(name or "").strip() for name in fields)


def _owner_kwargs(obj: Any, obj_type: str) -> Dict[str, Any]:
    return {
        "device": obj if obj_type == "device" else None,
        "component": obj if obj_type == "component" else None,
    }


# ---------------------------------------------------------------------------
# Создание
# ---------------------------------------------------------------------------
def init_passport_from_template(obj: Any, obj_type: str) -> Passport:
    """Создаёт рабочий паспорт и копирует в него операции и доп. поля из шаблона."""
    tpl = _template_of(obj)
    owner = _owner_kwargs(obj, obj_type)
    passport = Passport.objects.create(
        **owner,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=passport_title(obj, obj_type),
        serial_main=obj.serial_number,
    )
    if not tpl:
        return passport

    # btk_required обязателен: без него строка получает модельный default=False
    # и требование БТК теряется навсегда.
    rows = [
        PassportRow(
            passport=passport,
            **owner,
            order=r.order,
            operation=r.operation,
            content=r.content,
            norm=r.norm,
            responsible_role=r.responsible_role,
            btk_required=r.btk_required,
        )
        for r in tpl.rows.all().order_by("order", "id")
    ]
    if rows:
        PassportRow.objects.bulk_create(rows)

    extras = [
        PassportExtraField(passport=passport, name=ef.name, value=ef.default_value)
        for ef in tpl.extra_fields.all().order_by("id")
    ]
    if extras:
        PassportExtraField.objects.bulk_create(extras)
    return passport


def get_or_create_passport(obj: Any, obj_type: str) -> Passport:
    """Последний паспорт изделия или новый из шаблона.

    Страховка для записей, созданных до появления сигнала post_save.
    """
    return (
        obj.passports.order_by("-id").first()
        or init_passport_from_template(obj, obj_type)
    )


def sync_passport_header(passport: Passport, obj: Any, obj_type: str) -> None:
    """Держит title и serial_main паспорта в согласии с изделием."""
    new_title = passport_title(obj, obj_type)
    update_fields = []
    if passport.serial_main != obj.serial_number:
        passport.serial_main = obj.serial_number
        update_fields.append("serial_main")
    if passport.title != new_title:
        passport.title = new_title
        update_fields.append("title")
    if update_fields:
        passport.save(update_fields=update_fields)


# ---------------------------------------------------------------------------
# Устаревание паспорта
# ---------------------------------------------------------------------------
def passport_is_outdated(passport: Optional[Passport], obj: Any) -> bool:
    """Паспорт отстал от шаблона типа.

    Версии — быстрый путь, но редактор шаблона может не поднять version,
    поэтому дополнительно сравниваем структуру операций и состав доп. полей.
    Значения доп. полей не сравниваем: их правят в цехе, это не устаревание.
    """
    tpl = _template_of(obj)
    if tpl is None:
        return False
    if passport is None:
        return True
    if passport.template_id != tpl.id or passport.template_version != tpl.version:
        return True

    tpl_rows = _structure_signature(
        tpl.rows.order_by("order", "id").values_list(*STRUCTURE_FIELDS)
    )
    own_rows = _structure_signature(
        passport.rows.order_by("order", "id").values_list(*STRUCTURE_FIELDS)
    )
    if tpl_rows != own_rows:
        return True

    tpl_extra = _extra_signature(tpl.extra_fields.order_by("id").values_list("name", flat=True))
    own_extra = _extra_signature(passport.extra_fields.order_by("id").values_list("name", flat=True))
    return tpl_extra != own_extra


def last_operation_date(passport: Optional[Passport]) -> Optional[str]:
    """Максимальная дата отметки (исполнитель или БТК) по всем строкам."""
    if passport is None:
        return None
    dates = [
        d
        for pair in passport.rows.values_list("executor_date", "btk_date")
        for d in pair
        if d
    ]
    return max(dates).isoformat() if dates else None


def passport_values(passport: Optional[Passport], obj: Any, obj_type: str) -> Dict[str, Any]:
    """Паспортные производные поля для values карточки — один расчёт на все ручки."""
    tpl = _template_of(obj)
    return {
        "passport_outdated": passport_is_outdated(passport, obj),
        "passport_version": passport.template_version if passport else None,
        "passport_template_version": tpl.version if tpl else None,
        "last_operation_date": last_operation_date(passport),
    }


# ---------------------------------------------------------------------------
# Пересборка по актуальной версии шаблона
# ---------------------------------------------------------------------------
def rebuild_passport_from_template(passport: Passport, obj: Any, obj_type: str) -> Passport:
    """Пересобирает паспорт по шаблону, сохраняя отметки у совпавших операций.

    Совпадение — (№ п/п, наименование операции), дубликаты — по порядку 1:1.
    Строки правятся на месте: id сохраняются, отметки о выполнении у
    совпавших операций остаются нетронутыми. Если БТК по актуальному
    шаблону больше не требуется — старые БТК-отметки гасятся.
    Идемпотентно: если паспорт не устарел, пересборка не выполняется.
    """
    tpl = _template_of(obj)
    if tpl is None:
        raise ValidationError(NO_PASSPORT_TEMPLATE)

    if passport_is_outdated(passport, obj):
        owner = _owner_kwargs(obj, obj_type)
        with transaction.atomic():
            buckets: Dict[tuple, list] = {}
            for row in passport.rows.all().order_by("order", "id"):
                buckets.setdefault(_match_key(row.order, row.operation), []).append(row)

            keep_ids = set()
            for tr in tpl.rows.all().order_by("order", "id"):
                bucket = buckets.get(_match_key(tr.order, tr.operation))
                row = bucket.pop(0) if bucket else None
                if row is None:
                    row = PassportRow(passport=passport, **owner)
                row.order = tr.order
                row.operation = tr.operation
                row.content = tr.content
                row.norm = tr.norm
                row.responsible_role = tr.responsible_role
                row.btk_required = tr.btk_required
                if not tr.btk_required:
                    # БТК больше не нужен — старые отметки не должны давать двойную галочку
                    row.btk_id = None
                    row.btk_date = None
                    row.btk_actual = ""
                    row.btk_is_ok = False
                row.save()
                keep_ids.add(row.pk)
            passport.rows.exclude(pk__in=keep_ids).delete()

            # Доп. поля: совпавшие по имени сохраняют значение и id,
            # новые получают default_value шаблона, исчезнувшие удаляются.
            existing = {ef.name: ef for ef in passport.extra_fields.all()}
            tpl_names = set()
            for ef in tpl.extra_fields.all().order_by("id"):
                tpl_names.add(ef.name)
                if ef.name not in existing:
                    PassportExtraField.objects.create(
                        passport=passport, name=ef.name, value=ef.default_value,
                    )
            for name, ef in existing.items():
                if name not in tpl_names:
                    ef.delete()

            passport.template = tpl
            passport.template_version = tpl.version
            passport.save(update_fields=["template", "template_version", "updated_at"])

    sync_passport_header(passport, obj, obj_type)
    return passport


# ---------------------------------------------------------------------------
# Ответ сервера: гарантия полей, которые ждёт фронт
# ---------------------------------------------------------------------------
def passport_table_keys(specs: Iterable[dict]) -> List[str]:
    """Ключи паспортных таблиц из схемы (рабочий паспорт + доп. поля)."""
    keys = [s["key"] for s in (specs or []) if s.get("owner") == "passport" and s.get("key")]
    return keys or ["passport", "extra"]


def stamp_passport_tables(tables: Dict[str, Any], passport: Optional[Passport],
                          specs: Iterable[dict]) -> Dict[str, Any]:
    """Проставляет btk_required и заполняет пробелы completion в строках паспорта.

    Только дополняет: то, что уже положил attach_completion, не перезаписываем
    (setdefault), поэтому имена/подписи исполнителей остаются на месте.
    """
    if not isinstance(tables, dict) or passport is None:
        return tables

    by_id = {r["id"]: r for r in passport.rows.values(*ROW_FIELDS)}
    for key in passport_table_keys(specs):
        rows = tables.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            src = by_id.get(row.get("id"))
            if src is None:
                continue
            row["btk_required"] = bool(src["btk_required"])
            completion = row.get("completion")
            if not isinstance(completion, dict):
                completion = {}
                row["completion"] = completion
            completion.setdefault("responsible_role", src["responsible_role"] or "")
            completion.setdefault("actual", src["actual"] or "")
            completion.setdefault("is_ok", bool(src["is_ok"]))
            completion.setdefault("executor_id", src["executor_id"])
            completion.setdefault("executor_date", _iso(src["executor_date"]))
            completion.setdefault("btk_id", src["btk_id"])
            completion.setdefault("btk_date", _iso(src["btk_date"]))
            completion.setdefault("btk_actual", src["btk_actual"] or "")
            completion.setdefault("btk_is_ok", bool(src["btk_is_ok"]))
    return tables
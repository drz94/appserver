"""Бизнес-логика создания, сохранения и удаления экземпляров в производстве."""

import re
from datetime import date
from typing import Any, Dict, List

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import (
    apply_fields,
    assert_no_future_dates,
    validate_required,
)
from core_editor.tables import save_tables
from production.services.sources import get_sources, invalidate_sources_cache
from staff.models import Employee
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
)
from production.models import (
    ComponentInstance,
    DeviceInstance,
    Passport,
    PassportExtraField,
    PassportRow,
)
from production.services.selectors import (
    SCHEMA_BUILDERS,
    _panel_title,
    enrich_fields,
    extract_instance_tables,
    serialize_completion,
)
from production.services.tree import get_trees_data
from production.table_schema import production_tables_schema
from production.services import errors_messages as MSG
from production.services.relations import save_device_composition, save_component_membership

# ---------------------------------------------------------------------------
# Формирование заголовков
# ---------------------------------------------------------------------------

def _passport_title(obj: Any, obj_type: str) -> str:
    """Заголовок паспорта (Passport.title) — без слов 'Прибор'/'Компонент'.

    - Прибор:     "Паспорт {denotation} {short_name} №{serial}"
    - Компонент:  "Паспорт {short_name} [{designation}] №{serial}"
    """
    tpl = obj.template
    short = tpl.short_name or tpl.designation

    if obj_type == "device":
        parts = ["Паспорт"]
        if tpl.denotation:
            parts.append(tpl.denotation)
        parts.append(short)
        parts.append(f"№{obj.serial_number}")
        return " ".join(parts)

    # component
    if tpl.short_name and tpl.designation:
        return f"Паспорт {tpl.short_name} [{tpl.designation}] №{obj.serial_number}"
    return f"Паспорт {short} №{obj.serial_number}"



def _get_models(obj_type: str):
    if obj_type == "device":
        return DeviceInstance, DeviceTemplate
    if obj_type == "component":
        return ComponentInstance, ComponentTemplate
    raise ValidationError("Неверный тип объекта")


def _init_passport_from_template(obj: Any, obj_type: str) -> Passport:
    """Создаёт рабочий паспорт и копирует в него операции и доп. поля из шаблона."""
    tpl = obj.template.passport_template

    passport = Passport.objects.create(
        device=obj if obj_type == "device" else None,
        component=obj if obj_type == "component" else None,
        template=tpl,
        template_version=tpl.version if tpl else 0,
        title=_passport_title(obj, obj_type),
        serial_main=obj.serial_number,
    )

    if not tpl:
        return passport

    # Копируем строки операций
    rows_to_create = [
        PassportRow(
            passport=passport,
            device=obj if obj_type == "device" else None,
            component=obj if obj_type == "component" else None,
            order=r.order,
            operation=r.operation,
            content=r.content,
            norm=r.norm,
            responsible_role=r.responsible_role,
        )
        for r in tpl.rows.all().order_by("order", "id")
    ]
    if rows_to_create:
        PassportRow.objects.bulk_create(rows_to_create)

    # Копируем доп. поля (default_value шаблона → value экземпляра)
    extras_to_create = [
        PassportExtraField(
            passport=passport,
            name=ef.name,
            value=ef.default_value,
        )
        for ef in tpl.extra_fields.all().order_by("id")
    ]
    if extras_to_create:
        PassportExtraField.objects.bulk_create(extras_to_create)

    return passport


# ---------------------------------------------------------------------------
# Групповое создание по заводским номерам
# ---------------------------------------------------------------------------

_SERIAL_BUNCH_ALLOWED = re.compile(r"^[\d\s,\-]+$")
_SERIAL_BUNCH_MAX = 500  # страховка от случайного «1-999999999»


def expand_serial_numbers(value: Any) -> List[str]:
    """'100-102, 253' -> ['100', '101', '102', '253'].

    Допустимы только цифры, запятые, дефисы и пробелы. Пустые части
    пропускаются, повторы номеров схлопываются (порядок сохраняется).
    Любая другая строка — ValidationError «Проверьте заводские номера».
    """
    raw = str(value or "").strip()
    if not raw or not _SERIAL_BUNCH_ALLOWED.match(raw):
        raise ValidationError("Проверьте заводские номера")

    result: List[str] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = [b.strip() for b in part.split("-")]
            if len(bounds) != 2 or not all(b.isdigit() for b in bounds):
                raise ValidationError("Проверьте заводские номера")
            start, end = int(bounds[0]), int(bounds[1])
            if end < start or end - start + 1 > _SERIAL_BUNCH_MAX:
                raise ValidationError("Проверьте заводские номера")
            result.extend(str(n) for n in range(start, end + 1))
        elif part.isdigit():
            result.append(part)
        else:
            raise ValidationError("Проверьте заводские номера")

    if not result or len(result) > _SERIAL_BUNCH_MAX:
        raise ValidationError("Проверьте заводские номера")

    # Повторы в самой строке не создают одно и то же изделие дважды
    return list(dict.fromkeys(result))


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def create_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    values = body.get("values")
    if not isinstance(values, dict):
        values = {}

    inst_cls, tpl_cls = _get_models(obj_type)
    sources = get_sources()
    fields = enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
    editable_fields = [f for f in fields if not f.get("readonly")]

    validate_required(editable_fields, values)
    assert_no_future_dates(values, editable_fields)

    tpl_id = values.get("template_id")
    if not str(tpl_id).isdigit() or not tpl_cls.objects.filter(id=int(tpl_id)).exists():
        raise ValidationError("Выбран несуществующий шаблон изделия")

    # Зав. № может быть строкой вида "100-200, 253" — создаём все изделия разом
    serials = expand_serial_numbers(values.get("serial_number"))

    try:
        with transaction.atomic():
            existing = sorted(
                inst_cls.objects
                .filter(template_id=int(tpl_id), serial_number__in=serials)
                .values_list("serial_number", flat=True)
            )
            if existing:
                # Клиент предложит создать остальные и повторит запрос без них
                raise ConflictError(
                    "Изделия с такими заводскими номерами уже существуют: "
                    + ", ".join(existing),
                    payload={"existing_serials": existing},
                )

            model_fields = [f for f in editable_fields if f.get("target") == "self"]
            created_ids = []
            for serial in serials:
                obj = inst_cls()
                apply_fields(obj, {**values, "serial_number": serial}, model_fields)
                obj.save()

                if values.get("created_at"):
                    obj.created_at = values["created_at"]
                    obj.save(update_fields=["created_at"])

                created_ids.append(obj.id)
                # Рабочий паспорт создаётся сигналом post_save (production/signals.py)

        invalidate_sources_cache()
    except IntegrityError as exc:
        raise ConflictError("Изделие с таким заводским номером уже существует") from exc

    return {
        "object_id":   created_ids[0],   # первый — для авто-выбора в дереве
        "object_ids":  created_ids,
        "object_type": obj_type,
        "trees":       get_trees_data(),
    }


def save_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    """Сохранение карточки экземпляра: поля, таблицы и связи.

    Связи (состав прибора / входимость компонента) целиком проверяются
    и перезаписываются в relations.py; тексты ошибок — в errors_messages.
    """
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")
    values   = body.get("values") or {}
    tables_payload = body.get("tables") or {}

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError(MSG.BAD_REQUEST)

    inst_cls, _ = _get_models(obj_type)

    sources = get_sources()
    fields = [
        f for f in enrich_fields(SCHEMA_BUILDERS[obj_type](), sources)
        if not f.get("readonly") and not f.get("create_only")
    ]
    validate_required(fields, values)
    assert_no_future_dates(values, fields)

    try:
        with transaction.atomic():
            try:
                obj = (
                    inst_cls.objects
                    .select_related("template__passport_template")
                    .get(id=obj_id)
                )
            except inst_cls.DoesNotExist:
                raise NotFoundError(MSG.instance_not_found(obj_id))

            if values.get("created_at") == "":
                values["created_at"] = None

            apply_fields(obj, values, fields)
            obj.save()

            # Паспорт: берём последний или создаём из шаблона
            passport = (
                obj.passports.order_by("-id").first()
                or _init_passport_from_template(obj, obj_type)
            )

            # Синхронизируем заголовок и заводской номер с текущим объектом
            new_title = _passport_title(obj, obj_type)
            update_fields = []
            if passport.serial_main != obj.serial_number:
                passport.serial_main = obj.serial_number
                update_fields.append("serial_main")
            if passport.title != new_title:
                passport.title = new_title
                update_fields.append("title")
            if update_fields:
                passport.save(update_fields=update_fields)

            # Сохраняем таблицы по owner'ам (passport / instance).
            # readonly-таблицы (рабочий паспорт) не сохраняем: строки
            # не пересоздаются, отметки о выполнении остаются нетронутыми
            tables_spec    = production_tables_schema(obj_type)
            passport_specs = [
                s for s in tables_spec
                if s.get("owner") == "passport" and not s.get("ui", {}).get("readonly")
            ]
            instance_specs = [s for s in tables_spec if s.get("owner") == "instance"]

            save_tables(passport, tables_payload, passport_specs)
            if instance_specs:
                save_tables(obj, tables_payload, instance_specs)

            # Связи: состав прибора ИЛИ входимость компонента.
            # Два явных вызова вместо вложенного else — ловушки с отступами
            # больше нет. Дубли, норма qty по шаблону и занятые слоты
            # целевого прибора проверяются внутри relations.py —
            # в обе стороны кросс-редактирования.
            if obj_type == "device":
                save_device_composition(obj, body.get("relations"))
            else:
                save_component_membership(obj, body.get("relations"))

            updated_tables = extract_instance_tables(obj, passport, tables_spec)

    except IntegrityError as exc:
        # Уникальные индексы AssemblyHistory (дубль установки) и
        # unique_together по заводскому номеру
        raise ConflictError(MSG.INTEGRITY_CONFLICT) from exc

    return {
        "panel_title": _panel_title(obj, obj_type),
        "trees":       get_trees_data(),
        "tables":      updated_tables,
    }


def save_completion(body: Dict[str, Any]) -> Dict[str, Any]:
    """Отметка о выполнении операции рабочего паспорта (исполнитель + БТК)."""
    row_id = body.get("row_id")
    data   = body.get("completion") or {}
    if not str(row_id).isdigit():
        raise ValidationError("Некорректные параметры запроса")
    try:
        row = PassportRow.objects.get(id=int(row_id))
    except PassportRow.DoesNotExist:
        raise NotFoundError("Строка операции не найдена")

    def _emp_or_none(raw: Any, label: str):
        raw = str(raw or "").strip()
        if not raw:
            return None
        if not raw.isdigit() or not Employee.objects.filter(id=int(raw)).exists():
            raise ValidationError(f"Выбран несуществующий сотрудник ({label})")
        return int(raw)

    def _date_or_none(raw: Any, label: str):
        raw = str(raw or "").strip()
        if not raw:
            return None
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            raise ValidationError(f"Некорректная дата ({label})")
        if parsed > date.today():
            raise ValidationError(f"Дата ({label}) не может быть в будущем")
        return parsed

    row.responsible_role = str(data.get("responsible_role") or "").strip()[:20]
    row.executor_id      = _emp_or_none(data.get("executor_id"), "Исполнитель")
    row.executor_date    = _date_or_none(data.get("executor_date"), "Исполнитель")
    row.actual           = str(data.get("actual") or "").strip()
    # Галочка не живёт без ФИО — тихая серверная страховка (без алертов)
    row.is_ok            = bool(data.get("is_ok")) and bool(row.executor_id)
    row.btk_id           = _emp_or_none(data.get("btk_id"), "БТК")
    row.btk_date         = _date_or_none(data.get("btk_date"), "БТК")
    row.btk_actual       = str(data.get("btk_actual") or "").strip()
    row.btk_is_ok        = bool(data.get("btk_is_ok")) and bool(row.btk_id)
    row.save()

    return {"completion": serialize_completion(row)}


def delete_instance(body: Dict[str, Any]) -> Dict[str, Any]:
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Не указано изделие")

    inst_cls, _ = _get_models(obj_type)

    with transaction.atomic():
        try:
            obj = inst_cls.objects.get(id=obj_id)
        except inst_cls.DoesNotExist:
            raise NotFoundError(f"Изделие с ID {obj_id} не найдено")

        obj.passports.all().delete()
        obj.delete()

    return {
        "trees": get_trees_data(),
    }
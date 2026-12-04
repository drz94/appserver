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
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
)
from production.models import (
    ComponentInstance,
    DeviceInstance,
    Passport,
    PassportExtraField,
    PassportRow,
    AssemblyHistory,
)
from production.services.selectors import (
    SCHEMA_BUILDERS,
    _panel_title,
    enrich_fields,
    extract_instance_tables,
    serialize_completion,
)
from production.services.sources import get_sources
from production.services.tree import get_trees_data
from production.table_schema import production_tables_schema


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
    obj_type = body.get("object_type")
    obj_id   = body.get("object_id")
    values   = body.get("values") or {}
    tables_payload = body.get("tables") or {}

    if obj_type not in SCHEMA_BUILDERS or not obj_id:
        raise ValidationError("Некорректные параметры запроса")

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
                raise NotFoundError(f"Изделие с ID {obj_id} не найдено")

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

            # Сохраняем таблицы по owner'ам (passport / instance)
            tables_spec     = production_tables_schema(obj_type)
            # readonly-таблицы (рабочий паспорт) не сохраняем: строки не пересоздаются,
            # отметки о выполнении на них остаются нетронутыми
            passport_specs  = [
                s for s in tables_spec
                if s.get("owner") == "passport" and not s.get("ui", {}).get("readonly")
            ]
            instance_specs  = [s for s in tables_spec if s.get("owner") == "instance"]

            save_tables(passport, tables_payload, passport_specs)
            if instance_specs:
                save_tables(obj, tables_payload, instance_specs)

            valid_statuses = {AssemblyHistory.STATUS_INSTALLED, AssemblyHistory.STATUS_REMOVED}
            status_labels = dict(AssemblyHistory.STATUS_CHOICES)

            if obj_type == "device":
                raw_rows = body.get("relations") or []

                # Состав по шаблону: допустимые типы и лимиты количества
                comp_qty = {
                    link.component_id: link.qty
                    for link in obj.template.template_component_links.all()
                }
                sub_qty = {
                    link.subdevice_id: link.qty
                    for link in obj.template.subdevice_links.all()
                }

                # Разбираем строки таблицы «Состав прибора» один раз
                parsed_links = []   # [(kind, item_id, status)]
                seen_pairs = set()  # (kind, item_id, status) — дубли запрещены

                for r in raw_rows:
                    if not isinstance(r, dict):
                        continue
                    kind = r.get("kind")
                    item_id = str(r.get("id") or "").strip()
                    if kind not in ("component", "device") or not item_id.isdigit():
                        continue
                    item_id_int = int(item_id)
                    status = r.get("status") if r.get("status") in valid_statuses else AssemblyHistory.STATUS_INSTALLED

                    pair = (kind, item_id_int, status)
                    if pair in seen_pairs:
                        raise ValidationError(
                            f"«{r.get('label') or f'ID {item_id_int}'}» добавлен в таблицу дважды "
                            f"со статусом «{status_labels.get(status, status)}». "
                            "Измените статус одной из строк или удалите дубль."
                        )
                    seen_pairs.add(pair)
                    parsed_links.append((kind, item_id_int, status))

                comp_ids = [i for k, i, _ in parsed_links if k == "component"]
                dev_ids  = [i for k, i, _ in parsed_links if k == "device"]

                comp_map = {
                    c.id: c for c in ComponentInstance.objects
                    .select_related("template").filter(id__in=comp_ids)
                }
                dev_map = {
                    d.id: d for d in DeviceInstance.objects
                    .select_related("template").filter(id__in=dev_ids)
                }

                for kind, item_id, status in parsed_links:
                    item = comp_map.get(item_id) if kind == "component" else dev_map.get(item_id)
                    if item is None:
                        raise ValidationError(
                            f"В составе есть {'компонент' if kind == 'component' else 'прибор'} "
                            f"с ID {item_id}, которого нет в базе"
                        )

                    allowed_qty = comp_qty.get(item.template_id) if kind == "component" else sub_qty.get(item.template_id)
                    if allowed_qty is None:
                        tpl_name = item.template.short_name or item.template.designation
                        raise ValidationError(
                            f"«{tpl_name} зав. №{item.serial_number}» не входит в состав "
                            f"этого прибора по шаблону"
                        )

                    if kind == "device" and item_id == obj.id:
                        raise ValidationError("Прибор не может быть установлен сам в себя")

                # Лимит количества: установленных изделий одного типа не больше qty шаблона
                installed_counts: Dict[tuple, int] = {}
                for kind, item_id, status in parsed_links:
                    if status != AssemblyHistory.STATUS_INSTALLED:
                        continue
                    item = comp_map[item_id] if kind == "component" else dev_map[item_id]
                    key = (kind, item.template_id)
                    installed_counts[key] = installed_counts.get(key, 0) + 1

                for (kind, tpl_id), count in installed_counts.items():
                    limit = comp_qty.get(tpl_id) if kind == "component" else sub_qty.get(tpl_id)
                    if limit is not None and count > limit:
                        tpl_cls = ComponentTemplate if kind == "component" else DeviceTemplate
                        tpl_name_obj = tpl_cls.objects.filter(id=tpl_id).first()
                        tpl_name = (tpl_name_obj.short_name or tpl_name_obj.designation) if tpl_name_obj else f"#{tpl_id}"
                        raise ValidationError(
                            f"По шаблону в прибор входит не более {limit} шт. «{tpl_name}», "
                            f"а установлено {count}"
                        )

                # Изделие со статусом «Установлен» не может числиться в другом приборе
                installed_comp_ids = [
                    i for k, i, st in parsed_links
                    if k == "component" and st == AssemblyHistory.STATUS_INSTALLED
                ]
                if installed_comp_ids:
                    conflict_link = (
                        AssemblyHistory.objects.filter(
                            component_id__in=installed_comp_ids,
                            status=AssemblyHistory.STATUS_INSTALLED,
                        )
                        .exclude(device=obj)
                        .select_related("device__template", "component__template")
                        .first()
                    )
                    if conflict_link:
                        raise ConflictError(
                            f"Компонент №{conflict_link.component.serial_number} уже установлен в "
                            f"{conflict_link.device.template.short_name} №{conflict_link.device.serial_number}"
                        )

                installed_dev_ids = [
                    i for k, i, st in parsed_links
                    if k == "device" and st == AssemblyHistory.STATUS_INSTALLED
                ]
                if installed_dev_ids:
                    conflict_link = (
                        AssemblyHistory.objects.filter(
                            subdevice_id__in=installed_dev_ids,
                            status=AssemblyHistory.STATUS_INSTALLED,
                        )
                        .exclude(device=obj)
                        .select_related("device__template", "subdevice__template")
                        .first()
                    )
                    if conflict_link:
                        raise ConflictError(
                            f"Прибор №{conflict_link.subdevice.serial_number} уже установлен в "
                            f"{conflict_link.device.template.short_name} №{conflict_link.device.serial_number}"
                        )

                # Перезаписываем состав прибора
                obj.component_links.all().delete()
                links_to_create = [
                    AssemblyHistory(
                        device=obj,
                        component_id=item_id if kind == "component" else None,
                        subdevice_id=item_id if kind == "device" else None,
                        status=st,
                    )
                    for kind, item_id, st in parsed_links
                ]
                if links_to_create:
                    AssemblyHistory.objects.bulk_create(links_to_create)

            # ---------- Входимость (куда установлено изделие) ----------
            # Редактируется с карточки изделия — те же AssemblyHistory,
            # но записанные «с другой стороны» (device = родитель).
            # Для прибора строки приходят в body["parent_relations"],
            # для компонента — в body["relations"] (его таблица и есть входимость).
            parent_rows = (
                body.get("parent_relations") if obj_type == "device"
                else body.get("relations")
            )
            if parent_rows is not None:
                parsed_parents = []   # [(parent_device_id, status)]
                seen_parents = set()

                for r in parent_rows or []:
                    if not isinstance(r, dict):
                        continue
                    pid_raw = str(r.get("id") or "").strip()
                    if not pid_raw.isdigit():
                        continue
                    pid = int(pid_raw)
                    st = r.get("status") if r.get("status") in valid_statuses else AssemblyHistory.STATUS_INSTALLED

                    pair = (pid, st)
                    if pair in seen_parents:
                        raise ValidationError(
                            f"«{r.get('label') or f'ID {pid}'}» добавлен во входимость дважды "
                            f"со статусом «{status_labels.get(st, st)}». "
                            "Измените статус одной из строк или удалите дубль."
                        )
                    seen_parents.add(pair)
                    parsed_parents.append((pid, st))

                parent_map = {
                    d.id: d for d in DeviceInstance.objects
                    .select_related("template").filter(id__in=[p for p, _ in parsed_parents])
                }

                # Допустимые родители и лимиты количества — по шаблону текущего изделия
                if obj_type == "component":
                    parent_qty = {
                        link.device_id: link.qty
                        for link in DeviceTemplateComponent.objects.filter(component=obj.template)
                    }
                else:
                    parent_qty = {
                        link.parent_id: link.qty
                        for link in DeviceTemplateSubdevice.objects.filter(subdevice=obj.template)
                    }

                installed_parents = 0
                for pid, st in parsed_parents:
                    parent = parent_map.get(pid)
                    if parent is None:
                        raise ValidationError(
                            f"Во входимости есть прибор с ID {pid}, которого нет в базе"
                        )
                    if pid == obj.id:
                        raise ValidationError("Прибор не может быть установлен сам в себя")

                    allowed_qty = parent_qty.get(parent.template_id)
                    if allowed_qty is None:
                        tpl_name = parent.template.short_name or parent.template.designation
                        raise ValidationError(
                            f"По шаблону в прибор «{tpl_name}» текущее изделие не входит"
                        )

                    if st == AssemblyHistory.STATUS_INSTALLED:
                        installed_parents += 1
                        # Лимит с учётом уже установленных в этот прибор изделий того же типа
                        if obj_type == "component":
                            already = AssemblyHistory.objects.filter(
                                device_id=pid,
                                status=AssemblyHistory.STATUS_INSTALLED,
                                component__template_id=obj.template_id,
                            ).exclude(component=obj).count()
                        else:
                            already = AssemblyHistory.objects.filter(
                                device_id=pid,
                                status=AssemblyHistory.STATUS_INSTALLED,
                                subdevice__template_id=obj.template_id,
                            ).exclude(subdevice=obj).count()
                        if already + 1 > allowed_qty:
                            tpl_name = parent.template.short_name or parent.template.designation
                            raise ValidationError(
                                f"По шаблону в «{tpl_name} зав. №{parent.serial_number}» входит "
                                f"не более {allowed_qty} шт. таких изделий"
                            )

                if installed_parents > 1:
                    raise ValidationError(
                        "Изделие не может быть со статусом «Установлен» "
                        "в нескольких приборах одновременно"
                    )

                # Перезаписываем входимость изделия
                if obj_type == "component":
                    AssemblyHistory.objects.filter(component=obj).delete()
                    AssemblyHistory.objects.bulk_create([
                        AssemblyHistory(device_id=pid, component=obj, status=st)
                        for pid, st in parsed_parents
                    ])
                else:
                    AssemblyHistory.objects.filter(subdevice=obj).delete()
                    AssemblyHistory.objects.bulk_create([
                        AssemblyHistory(device_id=pid, subdevice=obj, status=st)
                        for pid, st in parsed_parents
                    ])

            updated_tables = extract_instance_tables(obj, passport, tables_spec)

    except IntegrityError as exc:
        raise ConflictError("Изделие с таким заводским номером уже существует") from exc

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
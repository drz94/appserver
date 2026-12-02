"""Бизнес-логика создания, сохранения и удаления экземпляров в производстве."""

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
from passport_manager.models import ComponentTemplate, DeviceTemplate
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

    try:
        with transaction.atomic():
            obj = inst_cls()
            model_fields = [f for f in editable_fields if f.get("target") == "self"]
            apply_fields(obj, values, model_fields)   # ← только self
            obj.save()

            if values.get("created_at"):
                obj.created_at = values["created_at"]
                obj.save(update_fields=["created_at"])

            # Рабочий паспорт создаётся сигналом post_save (production/signals.py)

        invalidate_sources_cache()
    except IntegrityError as exc:
        raise ConflictError("Изделие с таким заводским номером уже существует") from exc

    return {
        "object_id":   obj.id,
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
            passport_specs  = [s for s in tables_spec if s.get("owner") == "passport"]
            instance_specs  = [s for s in tables_spec if s.get("owner") == "instance"]

            save_tables(passport, tables_payload, passport_specs)
            if instance_specs:
                save_tables(obj, tables_payload, instance_specs)

            if obj_type == "device":
                raw_rows = body.get("relations") or []

                valid_statuses = {AssemblyHistory.STATUS_INSTALLED, AssemblyHistory.STATUS_REMOVED}
                status_labels = dict(AssemblyHistory.STATUS_CHOICES)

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

            updated_tables = extract_instance_tables(obj, passport, tables_spec)

    except IntegrityError as exc:
        raise ConflictError("Изделие с таким заводским номером уже существует") from exc

    return {
        "panel_title": _panel_title(obj, obj_type),
        "trees":       get_trees_data(),
        "tables":      updated_tables,
    }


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
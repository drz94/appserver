"""Бизнес-логика создания, сохранения и удаления экземпляров в производстве."""

from typing import Any, Dict, List

from django.db import IntegrityError, transaction

from core_editor.exceptions import ConflictError, NotFoundError, ValidationError
from core_editor.schema import apply_fields, validate_required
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
                allowed_tpl_ids = set(obj.template.components.values_list("id", flat=True))
                raw_rows = body.get("relations") or []

                # Разбираем строки таблицы «Установленные компоненты» один раз
                valid_statuses = {AssemblyHistory.STATUS_INSTALLED, AssemblyHistory.STATUS_REMOVED}
                status_labels = dict(AssemblyHistory.STATUS_CHOICES)
                parsed_links = []   # [(component_id, status)]
                seen_pairs = set()  # (component_id, status) — дубли запрещены

                for r in raw_rows:
                    if not isinstance(r, dict):
                        continue
                    comp_id = str(r.get("id") or "").strip()
                    if not (r.get("category") and r.get("subcategory") and comp_id.isdigit()):
                        continue
                    comp_id_int = int(comp_id)
                    status = r.get("status") if r.get("status") in valid_statuses else AssemblyHistory.STATUS_INSTALLED

                    pair = (comp_id_int, status)
                    if pair in seen_pairs:
                        comp = ComponentInstance.objects.select_related("template").filter(id=comp_id_int).first()
                        name = (
                            f"{comp.template.short_name or comp.template.designation} зав. №{comp.serial_number}"
                            if comp else f"ID {comp_id_int}"
                        )
                        raise ValidationError(
                            f"Компонент «{name}» добавлен в таблицу дважды "
                            f"со статусом «{status_labels.get(status, status)}». "
                            "Измените статус одной из строк или удалите дубль."
                        )
                    seen_pairs.add(pair)
                    parsed_links.append((comp_id_int, status))

                # Компонент со статусом «Установлен» не может числиться в другом приборе
                installed_ids = [cid for cid, st in parsed_links if st == AssemblyHistory.STATUS_INSTALLED]
                if installed_ids:
                    conflict_link = (
                        AssemblyHistory.objects.filter(
                            component_id__in=installed_ids,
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

                # Отсекаем компоненты, чьи типы не входят в состав прибора по шаблону
                existing_ids = set(
                    ComponentInstance.objects
                    .filter(id__in=[cid for cid, _ in parsed_links], template_id__in=allowed_tpl_ids)
                    .values_list("id", flat=True)
                )

                # Перезаписываем связи прибора
                obj.component_links.all().delete()
                links_to_create = [
                    AssemblyHistory(device=obj, component_id=cid, status=st)
                    for cid, st in parsed_links
                    if cid in existing_ids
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
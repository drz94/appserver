"""Карточки дашборда и лёгкое превью (только чтение)."""
from typing import Any, Dict

from django.db.models import Count
from django.urls import reverse
from django.utils import timezone

from core_editor.exceptions import NotFoundError, ValidationError
from passport_manager.models import ComponentTemplate, DeviceTemplate
from production.constants import DEVICE_STATUS_CHOICES
from production.models import ComponentInstance, DeviceInstance, PassportRow
from core_editor.utils import (
    fmt_date_ru, natural_sort_key, order_key,
    progress_label, progress_ratio,
)
from production.services.ui import panel_title


def get_instance_cards(obj_type: str, template_id: int, year: str,
                       sort_by: str = "serial") -> Dict[str, Any]:
    if obj_type == "device":
        model, tpl_model, url_name = DeviceInstance, DeviceTemplate, "production:open_device"
    elif obj_type == "component":
        model, tpl_model, url_name = ComponentInstance, ComponentTemplate, "production:open_component"
    else:
        raise ValidationError("Неизвестный тип изделия")

    tpl = tpl_model.objects.filter(id=template_id).first()
    if not tpl:
        raise NotFoundError("Шаблон не найден")

    qs = model.objects.filter(template_id=tpl.id)
    if year and year != "none":
        qs = qs.filter(created_at__year=int(year))
    items = list(qs.only("id", "serial_number", "status",
                         "created_at", "updated_at", "status_changed_at"))

    progress_data, last_op, last_executor = {}, {}, {}
    last_date, next_op = {}, {}
    days_prod, days_op, days_status = {}, {}, {}
    today = timezone.now().date()

    if items:
        inst_ids = [it.id for it in items]
        totals = {row[f"{obj_type}_id"]: row["total"] for row in (
            PassportRow.objects.filter(**{f"{obj_type}_id__in": inst_ids})
            .values(f"{obj_type}_id").annotate(total=Count("id")))}

        done_rows = (PassportRow.objects.select_related("executor")
                     .filter(is_ok=True, **{f"{obj_type}_id__in": inst_ids}))
        completed, best, next_best = {}, {}, {}
        for row in done_rows:
            inst_id = getattr(row, f"{obj_type}_id")
            completed[inst_id] = completed.get(inst_id, 0) + 1
            key = order_key(row.order)
            if inst_id not in best or key > best[inst_id]:
                best[inst_id] = key
                last_op[inst_id] = (f"{row.operation} • {row.content}"
                                    if row.content else row.operation)
                last_executor[inst_id] = str(row.executor) if row.executor else ""
            # дата последней операции — максимальная из дат исполнителя/БТК
            for d in (row.executor_date, row.btk_date):
                if d and (inst_id not in last_date or d > last_date[inst_id]):
                    last_date[inst_id] = d

        # Следующая операция — первая невыполненная по порядку
        pending_rows = (PassportRow.objects
                        .filter(is_ok=False, **{f"{obj_type}_id__in": inst_ids})
                        .only("order", "operation", f"{obj_type}_id"))
        for row in pending_rows:
            inst_id = getattr(row, f"{obj_type}_id")
            key = order_key(row.order)
            if inst_id not in next_best or key < next_best[inst_id]:
                next_best[inst_id] = key
                next_op[inst_id] = (f"{row.operation} • {row.content}"
                                    if row.content else row.operation)

        for it in items:
            t = totals.get(it.id, 0)
            c = completed.get(it.id, 0)
            progress_data[it.id] = {"completed": c, "total": t,
                                    "ratio": progress_ratio(c, t)}

    # Дни: на производстве (до сегодня; для «Сдан» — до даты сдачи),
    # с последней операции, с изменения статуса
    for it in items:
        changed = it.status_changed_at or it.updated_at or it.created_at
        end = (it.status_changed_at.date()
               if it.status == "stored" and it.status_changed_at else today)
        days_prod[it.id] = max((end - it.created_at.date()).days, 0)
        ld = last_date.get(it.id)
        days_op[it.id] = max((today - ld).days, 0) if ld else None
        days_status[it.id] = max((today - changed.date()).days, 0)

    if sort_by == "progress":
        items.sort(key=lambda o: progress_data.get(o.id, {}).get("ratio", 0.0), reverse=True)
    elif sort_by == "days_production":
        items.sort(key=lambda o: (-days_prod.get(o.id, 0), natural_sort_key(o.serial_number)))
    elif sort_by == "days_operation":
        # без операций — в конец; остальные по убыванию дней простоя
        items.sort(key=lambda o: (days_op.get(o.id) is None, -(days_op.get(o.id) or 0),
                                  natural_sort_key(o.serial_number)))
    elif sort_by == "date":
        items.sort(key=lambda o: (o.status_changed_at or o.updated_at or o.created_at),
                   reverse=True)
    else:
        items.sort(key=lambda o: natural_sort_key(o.serial_number))

    stats = {code: 0 for code, _ in DEVICE_STATUS_CHOICES}
    cards = []
    for it in items:
        if it.status in stats:
            stats[it.status] += 1
        changed = it.status_changed_at or it.updated_at or it.created_at
        prog = progress_data.get(it.id, {"completed": 0, "total": 0})
        cards.append({
            "id": it.id,
            "serial_number": it.serial_number,
            "status": it.status,
            "broken_description": it.broken_description or "",
            "status_display": it.get_status_display(),
            "status_changed_at": fmt_date_ru(changed),
            "created_at": fmt_date_ru(it.created_at),
            "executor_name": last_executor.get(it.id, ""),
            "last_operation": last_op.get(it.id, ""),
            "next_operation": next_op.get(it.id, ""),
            "progress": progress_label(prog["completed"], prog["total"]),
            "progress_ratio": prog["ratio"],
            "days_in_production": days_prod.get(it.id, 0),
            "days_since_operation": days_op.get(it.id),
            "days_since_status": days_status.get(it.id, 0),
            "url": reverse(url_name, args=[it.id]),
        })

    return {
        "type_title": tpl.display_name,
        "year": year or "none",
        "stats": {**stats, "total": len(items)},
        "status_choices": [{"key": c, "label": l} for c, l in DEVICE_STATUS_CHOICES],
        "cards": cards,
    }


def get_instance_preview(device_id=None, component_id=None) -> Dict[str, Any]:
    if device_id:
        obj = DeviceInstance.objects.select_related("template").filter(id=device_id).first()
        obj_type = "device"
    elif component_id:
        obj = ComponentInstance.objects.select_related("template").filter(id=component_id).first()
        obj_type = "component"
    else:
        raise ValidationError("Не передан id изделия")
    if not obj:
        raise NotFoundError("Изделие не найдено")

    tpl = obj.template
    changed = obj.status_changed_at or obj.updated_at or obj.created_at
    return {
        "id": obj.id,
        "panel_title": panel_title(obj, obj_type),
        "serial_number": obj.serial_number,
        "status": obj.status,
        "status_display": obj.get_status_display(),
        "status_changed_at": fmt_date_ru(changed),
        "category_display": tpl.get_category_display(),
        "subcategory_display": tpl.get_subcategory_display(),
        "designation": tpl.designation,
        "created_at": fmt_date_ru(obj.created_at),
        "production_url": reverse(f"production:open_{obj_type}", args=[obj.id]),
    }
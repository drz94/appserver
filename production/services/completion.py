"""Отметки о выполнении операций рабочего паспорта (исполнитель + БТК)."""
from datetime import date
from typing import Any, Dict, List

from core_editor.exceptions import NotFoundError, ValidationError
from production.models import PassportRow
from production.services import errors_messages as MSG
from staff.models import Employee


def serialize_completion(row: Any) -> Dict[str, Any]:
    """Отметки строки паспорта в JSON для фронта."""
    return {
        "responsible_role": row.responsible_role or "",
        "executor_id":      row.executor_id or "",
        "executor_date":    row.executor_date.isoformat() if row.executor_date else "",
        "actual":           row.actual or "",
        "is_ok":            bool(row.is_ok),
        "btk_id":           row.btk_id or "",
        "btk_date":         row.btk_date.isoformat() if row.btk_date else "",
        "btk_actual":       row.btk_actual or "",
        "btk_is_ok":        bool(row.btk_is_ok),
    }


def attach_completion(parent: Any, spec: Dict[str, Any],
                      rows: List[Dict[str, Any]]) -> None:
    """Подмешивает отметки в сериализованные строки таблицы (ui.completion).

    Паспорт readonly и не уходит в replace_rows при сохранении — ID строк
    стабильны, отметки живут на самих строках PassportRow.
    """
    ids = [r["id"] for r in rows if isinstance(r.get("id"), int)]
    if not ids:
        return
    qs = getattr(parent, spec["related_name"]).filter(id__in=ids)
    marks = {r.id: serialize_completion(r) for r in qs}
    for row in rows:
        mark = marks.get(row.get("id"))
        if mark:
            row["completion"] = mark


def _emp_or_none(raw: Any, label: str):
    raw = str(raw or "").strip()
    if not raw:
        return None
    if not raw.isdigit() or not Employee.objects.filter(id=int(raw)).exists():
        raise ValidationError(MSG.bad_employee(label))
    return int(raw)


def _date_or_none(raw: Any, label: str):
    raw = str(raw or "").strip()
    if not raw:
        return None
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        raise ValidationError(MSG.bad_date(label))
    if parsed > date.today():
        raise ValidationError(MSG.future_date(label))
    return parsed


def save_completion(body: Dict[str, Any]) -> Dict[str, Any]:
    """POST complete-operation: отметка исполнителя и БТК на строке паспорта."""
    row_id = body.get("row_id")
    data   = body.get("completion") or {}
    if not str(row_id).isdigit():
        raise ValidationError(MSG.BAD_REQUEST)
    try:
        row = PassportRow.objects.get(id=int(row_id))
    except PassportRow.DoesNotExist:
        raise NotFoundError(MSG.ROW_NOT_FOUND)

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
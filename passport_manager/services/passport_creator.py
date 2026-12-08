"""Шаблон паспорта: создание, клонирование, естественная нумерация строк."""
import re
from typing import Any, Dict

from core_editor.tables import extract_tables, save_tables
from passport_manager.models import (
    ComponentTemplate,
    DeviceTemplate,
    DeviceTemplateComponent,
    DeviceTemplateSubdevice,
    PassportTemplate,
)
from passport_manager.table_schema import passport_tables_schema


def get_or_create_passport(obj: Any) -> PassportTemplate:
    if obj.passport_template:
        return obj.passport_template
    tpl = PassportTemplate.objects.create(version=1)
    obj.passport_template = tpl
    obj.save(update_fields=["passport_template"])
    return tpl


def clone_passport_data(source_obj: Any, target_obj: Any, target_tpl: PassportTemplate) -> None:
    if source_obj.passport_template:
        spec = passport_tables_schema()
        save_tables(target_tpl, extract_tables(source_obj.passport_template, spec), spec)

    if isinstance(source_obj, DeviceTemplate):
        DeviceTemplateComponent.objects.bulk_create([
            DeviceTemplateComponent(device=target_obj, component_id=l.component_id, qty=l.qty)
            for l in source_obj.template_component_links.all()
        ])
        DeviceTemplateSubdevice.objects.bulk_create([
            DeviceTemplateSubdevice(parent=target_obj, subdevice_id=l.subdevice_id, qty=l.qty)
            for l in source_obj.subdevice_links.all()
        ])
    elif isinstance(source_obj, ComponentTemplate):
        DeviceTemplateComponent.objects.bulk_create([
            DeviceTemplateComponent(device_id=l.device_id, component=target_obj, qty=l.qty)
            for l in source_obj.template_device_links.all()
        ])


def natural_order_key(order_val: Any):
    """'1', '2', '10', '010', '10а' — в естественном числовом порядке."""
    s = str(order_val or "").strip()
    m = re.match(r"^(\d+)(.*)$", s)
    if m:
        return (0, int(m.group(1)), m.group(2).lower())
    return (1, 0, s.lower())


def fill_passport_orders(tables_payload: Dict[str, Any]) -> None:
    """Проставляет order с шагом 1 только там, где он не задан вручную."""
    rows = tables_payload.get("passport")
    if not isinstance(rows, list):
        return
    max_num = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        m = re.match(r"^(\d+)", str(r.get("order") or "").strip())
        if m:
            max_num = max(max_num, int(m.group(1)))
    for r in rows:
        if not isinstance(r, dict):
            continue
        has_data = str(r.get("operation") or "").strip() or str(r.get("content") or "").strip()
        if has_data and not str(r.get("order") or "").strip():
            max_num += 1
            r["order"] = str(max_num)
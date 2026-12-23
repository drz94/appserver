"""Обновление рабочего паспорта до актуальной версии шаблона."""
from typing import Any, Dict

from django.db import transaction

from core_editor.exceptions import NotFoundError, ValidationError
from production.models import (
    ComponentInstance, DeviceInstance, PassportExtraField, PassportRow,
)
from production.services.card import get_instance_details


def update_passport(data: Dict[str, Any]) -> Dict[str, Any]:
    """Точка входа для view: найти изделие, синхронизировать, вернуть свежие данные.

    Ответ собирается тем же сериализатором, что и get-instance, — строки
    приходят с completion в привычной форме; фронт берёт passport/extra.
    """
    obj_type = data.get("object_type")
    obj_id   = data.get("object_id")
    if obj_type == "device":
        model = DeviceInstance
    elif obj_type == "component":
        model = ComponentInstance
    else:
        raise ValidationError("Неизвестный тип изделия")

    obj = model.objects.filter(pk=obj_id).first()
    if not obj:
        raise NotFoundError("Изделие не найдено")

    sync_passport_with_template(obj, obj_type)

    details = (get_instance_details(device_id=obj.id) if obj_type == "device"
               else get_instance_details(component_id=obj.id))
    return {"tables": details["tables"], "values": details["values"]}


@transaction.atomic
def sync_passport_with_template(obj, obj_type: str):
    """Пересборка строк по шаблону с сохранением отметок о выполнении.

    Ключ совпадения операции: (order, operation). У совпавшей строки
    меняем только определение операции (content/norm/роль) — is_ok,
    executor, btk, даты и «фактическое» остаются нетронутыми.
    """
    passport = obj.passports.select_related("template").order_by("-id").first()
    if not passport or not passport.template:
        raise ValidationError("У изделия нет паспорта, привязанного к шаблону")

    tpl = passport.template
    if passport.template_version == tpl.version:
        return passport   # уже актуален — идемпотентно

    old_rows = {(r.order, r.operation): r for r in passport.rows.all()}
    keep = set()
    for t in tpl.rows.order_by("order", "id"):
        key = (t.order, t.operation)
        keep.add(key)
        row = old_rows.get(key)
        if row is None:
            row = PassportRow(passport=passport, order=t.order, operation=t.operation)
            setattr(row, obj_type, obj)   # device | component
        row.content = t.content
        row.norm = t.norm
        row.responsible_role = t.responsible_role
        row.save()

    for key, row in old_rows.items():
        if key not in keep:
            row.delete()

    # Доп. поля: значения совпавших сохраняются, новые — из шаблона
    existing = {f.name: f for f in passport.extra_fields.all()}
    tpl_names = set()
    for f in tpl.extra_fields.order_by("id"):
        tpl_names.add(f.name)
        if f.name not in existing:
            PassportExtraField.objects.create(
                passport=passport, name=f.name, value=f.default_value
            )
    for name, f in existing.items():
        if name not in tpl_names:
            f.delete()

    passport.template_version = tpl.version
    passport.save()
    return passport
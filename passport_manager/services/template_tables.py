"""Чтение таблиц шаблона паспорта + естественный порядок строк."""
from core_editor.tables import extract_tables
from passport_manager.services.helpers import order_key


def extract_template_tables(tpl, tables_spec):
    tables = extract_tables(tpl, tables_spec)
    if isinstance(tables.get("passport"), list):
        tables["passport"].sort(key=lambda r: (order_key(r.get("order")), r.get("id") or 0))
    return tables
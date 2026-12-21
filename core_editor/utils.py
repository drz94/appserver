import re

# Число с необязательной экспонентой: 1E-4, -2,5, .5, +3.
# Запятая заменяется на точку до проверки. inf/nan/подчёркивания не проходят.
_NUMBER_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


def clean_str(value) -> str:
    return str(value if value is not None else "").strip()


def as_int(value, default=None):
    try:
        return int(clean_str(value))
    except (TypeError, ValueError):
        return default


def as_number(value, default=None):
    """'1E-4', '1,5', '.5' → float. Мусор, inf/nan → default."""
    s = clean_str(value).replace(",", ".")
    if not _NUMBER_RE.match(s):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def is_number(value) -> bool:
    """Проверка «строка является числом» без исключений."""
    return as_number(value) is not None


def as_number_str(value, default=None):
    """Нормализованная строка числа для хранения: запятая → точка,
    экспонента сохраняется ('1E-4' остаётся '1E-4'). Мусор → default."""
    s = clean_str(value).replace(",", ".")
    return s if _NUMBER_RE.match(s) else default


def natural_sort_key(s):
    """'1','2','10','010' — список для сортировки строк/номеров."""
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r'(\d+)', clean_str(s))]


def order_key(value):
    """'1','2','10','010','10а' — кортеж для ORDER BY-подобной сортировки."""
    s = clean_str(value)
    m = re.match(r"^(\d+)(.*)$", s)
    if m:
        return (0, int(m.group(1)), m.group(2).lower())
    return (1, 0, s.lower())


def fmt_date_ru(value) -> str:
    return value.strftime("%d.%m.%Y") if value else ""


def iso_date(value) -> str:
    return value.isoformat() if value else ""


def progress_ratio(done: int, total: int) -> float:
    return done / total if total else 0.0


def progress_label(done: int, total: int) -> str:
    return f"{done} / {total}"
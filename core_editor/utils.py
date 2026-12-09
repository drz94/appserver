
import re


def clean_str(value) -> str:
    return str(value if value is not None else "").strip()


def as_int(value, default=None):
    try:
        return int(clean_str(value))
    except (TypeError, ValueError):
        return default


def natural_sort_key(s):
    """'1','2','10','010' — список для сортировки строк/номеров."""
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r'([0-9]+)', clean_str(s))]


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
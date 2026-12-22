import re

# Число с необязательной экспонентой: 1E-4, -2,5, .5, +3.
_NUMBER_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")

# Целые литералы: 12, 0xC0C0, 0b1010, 0o777 (регистр префикса и цифр любой).
_DEC_RE = re.compile(r"^[+-]?\d+$")
_HEX_RE = re.compile(r"^[+-]?0[xX][0-9a-fA-F]+$")
_BIN_RE = re.compile(r"^[+-]?0[bB][01]+$")
_OCT_RE = re.compile(r"^[+-]?0[oO][0-7]+$")


def clean_str(value) -> str:
    return str(value if value is not None else "").strip()


def as_int(value, default=None):
    try:
        return int(clean_str(value))
    except (TypeError, ValueError):
        return default


def as_int_literal(value, default=None):
    """'12', '0xC0C0', '0b1010', '0o777' → int. Мусор → default."""
    s = clean_str(value)
    if not s:
        return default
    sign = -1 if s.startswith("-") else 1
    body = s.lstrip("+-")
    try:
        if _HEX_RE.match(s):
            return sign * int(body[2:], 16)
        if _BIN_RE.match(s):
            return sign * int(body[2:], 2)
        if _OCT_RE.match(s):
            return sign * int(body[2:], 8)
        if _DEC_RE.match(s):
            return sign * int(body, 10)
    except ValueError:
        return default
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
    return as_number(value) is not None


def as_number_str(value, default=None):
    """Нормализованная строка числа: запятая → точка, экспонента сохраняется."""
    s = clean_str(value).replace(",", ".")
    return s if _NUMBER_RE.match(s) else default


def is_value_literal(value) -> bool:
    """Значение ячейки: целый литерал (в т.ч. hex) или число."""
    return as_int_literal(value) is not None or as_number(value) is not None


def as_value_str(value, default=None):
    """Нормализует литерал для хранения, сохраняя форму записи:
    '0xc0c0' → '0xC0C0', '1,5' → '1.5', '1E-4' → '1E-4'. Мусор → default.
    """
    s = clean_str(value)
    if not s:
        return default
    sign = "-" if s.startswith("-") else ""
    body = s.lstrip("+-")
    if _HEX_RE.match(s):
        return f"{sign}0x{body[2:].upper()}"
    if _BIN_RE.match(s):
        return f"{sign}0b{body[2:]}"
    if _OCT_RE.match(s):
        return f"{sign}0o{body[2:]}"
    if _DEC_RE.match(s):
        return str(as_int_literal(s))
    return as_number_str(s, default)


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
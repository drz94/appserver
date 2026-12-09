"""Мелкие общие помощники: разбор зав. номеров и естественная сортировка."""
import re
from typing import Any, List, NamedTuple

_SERIAL_BUNCH_ALLOWED = re.compile(r"^[\d\s,\-]+$")
_SERIAL_BUNCH_MAX = 500  # страховка от случайного «1-999999999»

def clean_str(value) -> str:
    return str(value if value is not None else "").strip()


def as_int(value, default=None):
    try:
        return int(clean_str(value))
    except (TypeError, ValueError):
        return default


def fmt_date_ru(value) -> str:
    return value.strftime("%d.%m.%Y") if value else ""


def iso_date(value) -> str:
    return value.isoformat() if value else ""


def progress_ratio(done: int, total: int) -> float:
    return done / total if total else 0.0


def progress_label(done: int, total: int) -> str:
    return f"{done} / {total}"


def template_name(tpl) -> str:
    return tpl.short_name or tpl.designation


def order_key(value):
    """'1','2','10','010','10а' — tuple form for ORDER BY-like sorting."""
    s = clean_str(value)
    m = re.match(r"^(\d+)(.*)$", s)
    if m:
        return (0, int(m.group(1)), m.group(2).lower())
    return (1, 0, s.lower())


class SerialsResult(NamedTuple):
    serials: List[str]
    error: str = ""         

    @property
    def ok(self) -> bool:
        return not self.error


def expand_serial_numbers(value: Any) -> SerialsResult:
    raw = str(value or "").strip()
    if not raw:
        return SerialsResult([], "empty")
    if not _SERIAL_BUNCH_ALLOWED.match(raw):
        return SerialsResult([], "chars")

    result: List[str] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = [b.strip() for b in part.split("-")]
            if len(bounds) != 2 or not all(b.isdigit() for b in bounds):
                return SerialsResult([], "range")
            start, end = int(bounds[0]), int(bounds[1])
            if end < start:
                return SerialsResult([], "range")
            if end - start + 1 > _SERIAL_BUNCH_MAX:
                return SerialsResult([], "limit")
            result.extend(str(n) for n in range(start, end + 1))
        elif part.isdigit():
            result.append(part)
        else:
            return SerialsResult([], "chars")

    if not result:
        return SerialsResult([], "empty")
    if len(result) > _SERIAL_BUNCH_MAX:
        return SerialsResult([], "limit")
    return SerialsResult(list(dict.fromkeys(result)), "")


def natural_sort_key(s):
    """'1', '2', '10', '010' — естественный числовой порядок."""
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r'([0-9]+)', str(s or '').strip())]
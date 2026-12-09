"""Мелкие общие помощники: разбор зав. номеров и естественная сортировка."""
import re
from typing import Any, List, NamedTuple
from core_editor.utils import clean_str

_SERIAL_BUNCH_ALLOWED = re.compile(r"^[\d\s,\-]+$")
_SERIAL_BUNCH_MAX = 500  # страховка от случайного «1-999999999»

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
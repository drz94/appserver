"""Мелкие общие помощники: разбор зав. номеров и естественная сортировка."""
import re
from typing import Any, List

from core_editor.exceptions import ValidationError
from production.services import errors_messages as MSG

_SERIAL_BUNCH_ALLOWED = re.compile(r"^[\d\s,\-]+$")
_SERIAL_BUNCH_MAX = 500  # страховка от случайного «1-999999999»


def expand_serial_numbers(value: Any) -> List[str]:
    """'100-102, 253' -> ['100','101','102','253']; повторы схлопываются."""
    raw = str(value or "").strip()
    if not raw or not _SERIAL_BUNCH_ALLOWED.match(raw):
        raise ValidationError(MSG.BAD_SERIALS)
    result: List[str] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = [b.strip() for b in part.split("-")]
            if len(bounds) != 2 or not all(b.isdigit() for b in bounds):
                raise ValidationError(MSG.BAD_SERIALS)
            start, end = int(bounds[0]), int(bounds[1])
            if end < start or end - start + 1 > _SERIAL_BUNCH_MAX:
                raise ValidationError(MSG.BAD_SERIALS)
            result.extend(str(n) for n in range(start, end + 1))
        elif part.isdigit():
            result.append(part)
        else:
            raise ValidationError(MSG.BAD_SERIALS)
    if not result or len(result) > _SERIAL_BUNCH_MAX:
        raise ValidationError(MSG.BAD_SERIALS)
    return list(dict.fromkeys(result))


def natural_sort_key(s):
    """'1', '2', '10', '010' — естественный числовой порядок."""
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r'([0-9]+)', str(s or '').strip())]
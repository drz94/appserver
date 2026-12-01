"""Реестр справочников (enum/fk) с ленивым построением и кэшем."""

import time
from typing import Any, Callable, Dict, List, Optional

from .exceptions import ValidationError

_DEFAULT_TTL = 60  # секунд
_GLOBAL_CACHE: Dict[str, Dict[str, Any]] = {}

from passport_manager.constants import (
    COMPONENT_CATEGORY_CHOICES,
    COMPONENT_SUBCATEGORY_CHOICES,
    DEVICE_CATEGORY_CHOICES,
    DEVICE_SUBCATEGORY_CHOICES,
    DOC_TYPE_CHOICES,
)


def _flatten_grouped_choices(grouped: Any) -> List[Dict[str, str]]:
    if isinstance(grouped, dict):
        result: List[Dict[str, str]] = []
        for cat_code, items in grouped.items():
            for val, label in items:
                result.append({
                    "value": val,
                    "label": str(label),
                    "category": str(cat_code),
                })
        return result
    return [{"value": val, "label": str(label)} for val, label in grouped]


def build_sources(
    registry: Dict[str, Callable[[], List[Any]]],
    ttl: int = _DEFAULT_TTL,
    cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, List[Any]]:
    """Собирает {source_name: [ {value, label}, ... ]} с кэшированием по TTL."""
    if cache is not None:
        active_cache = cache
    else:
        active_cache = _GLOBAL_CACHE

    now = time.monotonic()
    result: Dict[str, List[Any]] = {}

    for name, builder in registry.items():
        entry = active_cache.get(name)
        if entry is not None and (now - entry["ts"]) < ttl:
            result[name] = entry["data"]
            continue

        try:
            data = builder()
        except Exception as exc:
            raise ValidationError(f"Не удалось построить справочник {name}: {exc}") from exc

        if not isinstance(data, list):
            type_name = type(data).__name__
            raise ValidationError(
                f"Справочник {name} должен возвращать список, получено {type_name}"
            )

        active_cache[name] = {"data": data, "ts": now}
        result[name] = data

    return result


def clear_cache(name=None):
    if name is None:
        _GLOBAL_CACHE.clear()
    else:
        _GLOBAL_CACHE.pop(name, None)
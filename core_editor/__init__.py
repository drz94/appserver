"""Движок редакторов: не знает предметной области, не знает HTTP-фреймворка
(кроме http.py). Приложения импортируют отсюда чистые функции и исключения.
"""

from .exceptions import (
    EditorError,
    ValidationError,
    NotFoundError,
    ConflictError,
)

__all__ = [
    "EditorError",
    "ValidationError",
    "NotFoundError",
    "ConflictError",
]
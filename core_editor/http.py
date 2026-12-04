"""Тонкий слой над HTTP: парсинг body, маппинг исключений на JsonResponse."""

import functools
import json
import logging
from typing import Any, Dict

from django.http import JsonResponse

from .exceptions import EditorError, ValidationError

logger = logging.getLogger(__name__)


def json_body(request: Any) -> Dict[str, Any]:
    """Парсит JSON-тело запроса. Кидает ValidationError на битый JSON."""
    if not request.body:
        return {}

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Некорректный JSON: {exc.msg}") from exc

    if not isinstance(body, dict):
        raise ValidationError("Тело запроса должно быть JSON-объектом")

    return body


def handle_errors(view_func):
    """Декоратор: EditorError -> JsonResponse({"success": false, "error": ...}, status)."""

    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        try:
            return view_func(request, *args, **kwargs)
        except EditorError as exc:
            return JsonResponse(
                {"success": False, "error": exc.message, **exc.payload},
                status=exc.status,
            )
        except Exception:
            logger.exception("Unhandled error in %s", view_func.__name__)
            return JsonResponse(
                {"success": False, "error": "Внутренняя ошибка сервера"},
                status=500,
            )

    return wrapper
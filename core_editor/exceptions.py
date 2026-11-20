#доменные ошибки

"""Доменные исключения редактора.

Вьюхи ловят EditorError и маппят на HTTP-коды в core_editor.http.handle_errors.
Сервисы кидают эти исключения вместо JsonResponse — так их можно тестировать
без HTTP и переиспользовать в других контекстах (management-команды, Celery).
"""


class EditorError(Exception):
    """Базовая ошибка редактора. Всё, что наследуется, маппится на HTTP-код."""
    status = 400

    def __init__(self, message: str = ""):
        super().__init__(message)
        self.message = message or self.__class__.__name__


class ValidationError(EditorError):
    """Невалидные входные данные / нарушены бизнес-правила. HTTP 400."""
    status = 400


class NotFoundError(EditorError):
    """Объект не найден. HTTP 404."""
    status = 404


class ConflictError(EditorError):
    """Нарушена уникальность / конфликт состояния. HTTP 409."""
    status = 409
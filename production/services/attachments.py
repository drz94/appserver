"""Отдача файлов дополнительных документов приборов (DeviceDocument).

Проверка путей и браузер сетевой папки живут в passport_manager
(attachments.py) и переиспользуются production через его URL'ы;
здесь только выдача файла по id документа прибора.
"""

import mimetypes
import os
from typing import Any, Tuple
from urllib.parse import quote

from django.http import Http404

from production.models import DeviceDocument


def _clean_unc_path(raw_path: Any) -> str:
    """Очищает путь от пробелов и случайных кавычек при копировании из Проводника."""
    return str(raw_path or "").strip().strip('"').strip("'")


def get_document_stream(document_id: int) -> Tuple[Any, str, str]:
    """Возвращает файловый поток, content_type и заголовок Content-Disposition."""
    try:
        document = DeviceDocument.objects.get(id=document_id)
    except DeviceDocument.DoesNotExist:
        raise Http404("Документ не найден в базе данных")

    file_path = _clean_unc_path(document.url)
    if not os.path.isfile(file_path):
        raise Http404("Файл недоступен на сетевом диске")

    filename = os.path.basename(file_path)
    content_type, _ = mimetypes.guess_type(file_path)
    content_type = content_type or "application/octet-stream"
    disposition = f"inline; filename*=UTF-8''{quote(filename)}"

    return open(file_path, "rb"), content_type, disposition

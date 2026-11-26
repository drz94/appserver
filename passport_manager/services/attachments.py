import mimetypes
import os
from typing import Any, Dict, Tuple
from urllib.parse import quote
from django.http import Http404
from passport_manager.models import PassportAttachment
ALLOWED_ROOT = r"\\192.168.0.2\technology programs"

def _clean_unc_path(raw_path: Any) -> str:
    """Очищает путь от пробелов и случайных кавычек при копировании из Проводника."""
    return str(raw_path or "").strip().strip('"').strip("'")


def check_attachment_path(raw_url: Any) -> Dict[str, Any]:
    """Проверяет доступность файла по сетевому пути."""
    file_path = _clean_unc_path(raw_url)
    if not file_path:
        return {"exists": False, "reason": "Путь к файлу не указан."}

    # Защита: разрешаем проверять только сетевые пути (\\server\...), а не локальные диски сервера
    if not file_path.startswith("\\\\"):
        return {"exists": False, "reason": "Допускаются только сетевые пути формата \\\\сервер\\папка\\файл"}

    if not os.path.exists(file_path):
        return {"exists": False, "reason": "Файл не найден или у сервера нет прав доступа к сетевой папке."}

    if not os.path.isfile(file_path):
        return {"exists": False, "reason": "Указанный путь ведет к папке, а не к файлу."}

    return {"exists": True, "reason": ""}


def get_attachment_stream(attachment_id: int) -> Tuple[Any, str, str]:
    """Возвращает файловый поток, content_type и заголовок Content-Disposition."""
    try:
        attachment = PassportAttachment.objects.get(id=attachment_id)
    except PassportAttachment.DoesNotExist:
        raise Http404("Вложение не найдено в базе данных")

    file_path = _clean_unc_path(attachment.url)
    if not os.path.isfile(file_path):
        raise Http404("Файл недоступен на сетевом диске")

    filename = os.path.basename(file_path)
    content_type, _ = mimetypes.guess_type(file_path)
    content_type = content_type or "application/octet-stream"
    disposition = f"inline; filename*=UTF-8''{quote(filename)}"

    return open(file_path, "rb"), content_type, disposition
    
def browse_network_dir(raw_path: Any = None) -> Dict[str, Any]:
    """Возвращает список подпапок и файлов по сетевому пути."""
    root_norm = os.path.normpath(ALLOWED_ROOT)
    target = _clean_unc_path(raw_path) or root_norm
    target_norm = os.path.normpath(target)

    # Защита: не даём уйти выше ALLOWED_ROOT или на локальные диски сервера
    if not target_norm.lower().startswith(root_norm.lower()):
        target_norm = root_norm

    if not os.path.isdir(target_norm):
        return {
            "current_path": target_norm,
            "parent_path": None,
            "folders": [],
            "files": [],
            "error": "Папка недоступна или не существует",
        }

    parent_path = None
    if target_norm.lower() != root_norm.lower():
        parent_path = os.path.dirname(target_norm)

    folders, files = [], []
    try:
        with os.scandir(target_norm) as entries:
            for entry in entries:
                if entry.name.startswith(".") or entry.name.startswith("~"):
                    continue
                if entry.is_dir():
                    folders.append({"name": entry.name, "path": entry.path})
                elif entry.is_file():
                    files.append({"name": entry.name, "path": entry.path})
    except PermissionError:
        return {
            "current_path": target_norm,
            "parent_path": parent_path,
            "folders": [],
            "files": [],
            "error": "Нет прав доступа к этой папке",
        }

    folders.sort(key=lambda x: x["name"].lower())
    files.sort(key=lambda x: x["name"].lower())

    return {
        "current_path": target_norm,
        "parent_path": parent_path,
        "folders": folders,
        "files": files,
        "error": "",
    }
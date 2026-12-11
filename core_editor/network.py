import mimetypes
import os
from typing import Any, Dict, Optional
from urllib.parse import quote

from django.conf import settings
from django.http import FileResponse, Http404


def clean_unc_path(raw_path: Any) -> str:
    """Очищает путь от пробелов и случайных кавычек при копировании из Проводника."""
    return str(raw_path or "").strip().strip('"').strip("'")


def _get_allowed_roots() -> tuple:
    return tuple(getattr(settings, "ALLOWED_NETWORK_ROOTS", ()))


def _get_matched_root(path: str) -> Optional[str]:
    target_norm = os.path.normpath(path).lower().rstrip("\\")
    for root in _get_allowed_roots():
        root_norm = os.path.normpath(root).lower().rstrip("\\")
        if target_norm == root_norm or target_norm.startswith(root_norm + "\\"):
            return os.path.normpath(root)
    return None


def check_attachment_path(raw_url: Any) -> Dict[str, Any]:
    file_path = clean_unc_path(raw_url)
    if not file_path:
        return {"exists": False, "reason": "Путь к файлу не указан."}
    if not file_path.startswith("\\\\"):
        return {"exists": False, "reason": "Допускаются только сетевые пути формата \\\\сервер\\папка\\файл"}
    if not _get_matched_root(file_path):
        return {"exists": False, "reason": "Указанный сетевой путь не входит в список разрешенных."}
    if not os.path.exists(file_path):
        return {"exists": False, "reason": "Файл не найден или у сервера нет прав доступа к сетевой папке."}
    if not os.path.isfile(file_path):
        return {"exists": False, "reason": "Указанный путь ведет к папке, а не к файлу."}
    return {"exists": True, "reason": ""}


def serve_network_file(file_path: str) -> FileResponse:
    """Универсальная отдача сетевого файла."""
    clean_path = clean_unc_path(file_path)
    if not _get_matched_root(clean_path) or not os.path.isfile(clean_path):
        raise Http404("Файл недоступен или находится вне разрешенных директорий")

    filename = os.path.basename(clean_path)
    content_type, _ = mimetypes.guess_type(clean_path)
    content_type = content_type or "application/octet-stream"

    response = FileResponse(open(clean_path, "rb"), content_type=content_type)
    response["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(filename)}"
    return response


def _roots_listing() -> list:
    """Список разрешённых корней для верхнего поля проводника."""
    return [
        {"name": os.path.basename(os.path.normpath(r)) or r, "path": os.path.normpath(r)}
        for r in _get_allowed_roots()
    ]


def browse_network_dir(raw_path: Any = None) -> Dict[str, Any]:
    """Возвращает список подпапок и файлов по сетевому пути."""
    target = clean_unc_path(raw_path)

    if not target:
        return {
            "current_path": "",
            "parent_path": None,
            "folders": _roots_listing(),
            "files": [],
            "roots": _roots_listing(),
            "error": "",
        }

    target_norm = os.path.normpath(target)
    matched_root = _get_matched_root(target_norm)

    if not matched_root:
        return browse_network_dir(None)

    if not os.path.isdir(target_norm):
        return {
            "current_path": target_norm,
            "parent_path": "",
            "folders": [],
            "files": [],
            "roots": _roots_listing(),
            "error": "Папка недоступна или не существует",
        }

    parent_path = "" if target_norm.lower() == matched_root.lower() else os.path.dirname(target_norm)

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
            "roots": _roots_listing(),
            "error": "Нет прав доступа к этой папке",
        }

    folders.sort(key=lambda x: x["name"].lower())
    files.sort(key=lambda x: x["name"].lower())

    return {
        "current_path": target_norm,
        "parent_path": parent_path,
        "folders": folders,
        "files": files,
        "roots": _roots_listing(),
        "error": "",
    }
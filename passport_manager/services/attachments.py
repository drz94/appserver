import mimetypes
import os
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote
from django.http import Http404
from passport_manager.models import PassportAttachment

ALLOWED_ROOTS = (
    r"\\192.168.0.2\technology programs",
    r"\\192.168.0.2\pribor",
    r"\\192.168.0.2\programm_work",
    r"\\192.168.0.6\Common\Reshenie",
)


def _clean_unc_path(raw_path: Any) -> str:
    """Очищает путь от пробелов и случайных кавычек при копировании из Проводника."""
    return str(raw_path or "").strip().strip('"').strip("'")


def _get_matched_root(path: str) -> Optional[str]:
    """Возвращает разрешенный корневой путь, если path находится внутри него, иначе None.

    ВАЖНО: commonpath здесь ненадёжен — для корня вида \\сервер\\шара
    (это «диск» с точки зрения Windows) он возвращает путь с хвостовым
    слешем, и сравнение с корнем без слеша ломается. Поэтому простое
    сравнение префиксов с границей по разделителю.
    """
    target_norm = os.path.normpath(path).lower().rstrip("\\")
    for root in ALLOWED_ROOTS:
        root_norm = os.path.normpath(root).lower().rstrip("\\")
        if target_norm == root_norm or target_norm.startswith(root_norm + "\\"):
            return os.path.normpath(root)
    return None


def check_attachment_path(raw_url: Any) -> Dict[str, Any]:
    """Проверяет доступность файла по сетевому пути."""
    file_path = _clean_unc_path(raw_url)
    if not file_path:
        return {"exists": False, "reason": "Путь к файлу не указан."}

    if not file_path.startswith("\\\\"):
        return {"exists": False, "reason": "Допускаются только сетевые пути формата \\\\сервер\\папка\\файл"}

    # Опционально: ограничить проверку только разрешенными папками
    if not _get_matched_root(file_path):
        return {"exists": False, "reason": "Указанный сетевой путь не входит в список разрешенных."}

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
    if not _get_matched_root(file_path) or not os.path.isfile(file_path):
        raise Http404("Файл недоступен или находится вне разрешенных директорий")

    filename = os.path.basename(file_path)
    content_type, _ = mimetypes.guess_type(file_path)
    content_type = content_type or "application/octet-stream"
    disposition = f"inline; filename*=UTF-8''{quote(filename)}"

    return open(file_path, "rb"), content_type, disposition


def _roots_listing() -> list:
    """Список разрешённых корней для верхнего поля проводника."""
    return [
        {"name": os.path.basename(os.path.normpath(r)) or r, "path": os.path.normpath(r)}
        for r in ALLOWED_ROOTS
    ]


def browse_network_dir(raw_path: Any = None) -> Dict[str, Any]:
    """Возвращает список подпапок и файлов по сетевому пути."""
    target = _clean_unc_path(raw_path)

    # Если путь не передан — показываем список всех разрешенных корневых директорий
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

    # Защита: если путь вне ALLOWED_ROOTS — сбрасываем в список корней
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

    # Если мы находимся прямо в корневой папке, переход наверх ("") вернет к списку всех корней
    if target_norm.lower() == matched_root.lower():
        parent_path = ""
    else:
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
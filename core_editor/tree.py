"""Сборка дерева навигации произвольной вложенности."""

from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

EMPTY_LABEL = "Без категории"
DEFAULT_EMPTY_MESSAGE = "Изделия не найдены"


def _default_id(obj: Any) -> Any:
    return getattr(obj, "id", None)


def build_tree(
    items: Iterable[Any],
    key_fn: Callable[[Any], Iterable[Any]],
    title_fn: Callable[[Any], str],
    id_fn: Optional[Callable[[Any], Any]] = None,
    empty_label: str = EMPTY_LABEL,
    empty_message: str = DEFAULT_EMPTY_MESSAGE,
    extra_fn: Optional[Callable[[Any], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Собирает дерево из итерируемого объекта."""
    if id_fn is None:
        id_fn = _default_id

    root: Dict[str, Any] = {
        "type": "branch",
        "title": "",
        "children": [],
        "empty_message": empty_message,
    }
    index: Dict[Tuple[str, ...], Dict[str, Any]] = {(): root}

    for item in items:
        raw_keys = key_fn(item)
        if not raw_keys:
            continue

        clean_keys: List[str] = []
        for k in raw_keys:
            if k is not None and str(k).strip() != "":
                clean_keys.append(str(k).strip())
            else:
                clean_keys.append(empty_label)

        # Спускаемся или создаём ветки по всем уровням пути
        path: Tuple[str, ...] = ()
        parent = root
        for key in clean_keys:
            path = path + (key,)
            node = index.get(path)
            if node is None:
                node = {"type": "branch", "title": key, "children": []}
                parent["children"].append(node)
                index[path] = node
            parent = node

        leaf = {
            "type": "leaf",
            "id": id_fn(item),
            "title": title_fn(item),
        }
        if extra_fn:
            leaf.update(extra_fn(item) or {})
        parent["children"].append(leaf)

    return root


def is_empty(tree: Dict[str, Any]) -> bool:
    """True, если в дереве нет ни одного листа."""
    if not tree:
        return True
    if tree.get("type") != "branch":
        return True
    if not tree.get("children"):
        return True
    return False
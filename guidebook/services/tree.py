"""Единый реестр разделов справки + оглавление для createTree.js.

Новая статья = одна запись в GUIDEBOOK_SECTIONS + один HTML-файл по пути template.
"""
from typing import Any, Dict, List

GUIDEBOOK_SECTIONS: List[Dict[str, Any]] = [
    {
        "title": "Приложения",
        "items": [
            {
                "id": "apps/main",
                "title": "Главная страница",
                "template": "guidebook/articles/apps/main.html",
                "stub": True,
            },
            {
                "id": "apps/passport_manager",
                "title": "Редактор паспортов",
                "template": "guidebook/articles/apps/passport_manager.html",
                "stub": True,
            },
            {
                "id": "apps/production",
                "title": "Журнал приборов",
                "template": "guidebook/articles/apps/production.html",
                "stub": True,
            },
            {
                "id": "apps/configuration_manager",
                "title": "Редактор конфигураций",
                "template": "guidebook/articles/apps/configuration_manager.html",
                "stub": True,
            },
        ],
    },
    {
        "title": "Для разработчиков",
        "items": [
            {
                "id": "for_developers/structure",
                "title": "Структура проекта",
                "template": "guidebook/articles/for_developers/structure.html",
            },
            {
                "id": "for_developers/creating_an_app",
                "title": "Добавление нового приложения",
                "template": "guidebook/articles/for_developers/creating_an_app.html",
            },
            {
                "id": "for_developers/structure_app",
                "title": "Структура приложения",
                "template": "guidebook/articles/for_developers/structure_app.html",
            },
            {
                "id": "for_developers/add_table_on_panel",
                "title": "Добавить таблицу в приложение",
                "template": "guidebook/articles/for_developers/add_table_on_panel.html",
            },
        ],
    },
]

ARTICLES_FLAT: List[Dict[str, Any]] = [
    {**item, "section": section["title"]}
    for section in GUIDEBOOK_SECTIONS
    for item in section["items"]
]

ARTICLES_MAP: Dict[str, Dict[str, Any]] = {item["id"]: item for item in ARTICLES_FLAT}


def get_guidebook_tree() -> Dict[str, Any]:
    """Дерево разделов в формате branch/leaf для createTree.js."""
    if not GUIDEBOOK_SECTIONS:
        return {"type": "branch", "children": [], "empty_message": "Разделы не найдены"}

    category_nodes = [
        {
            "type": "branch",
            "title": section["title"],
            "children": [
                {
                    "type": "leaf",
                    "id": item["id"],
                    "title": item["title"],
                    "stub": item.get("stub", False),
                }
                for item in section["items"]
            ],
        }
        for section in GUIDEBOOK_SECTIONS
    ]
    return {
        "type": "branch",
        "children": category_nodes,
        "empty_message": "Разделы не найдены",
    }
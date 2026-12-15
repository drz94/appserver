"""Рендер статей. Источник данных — реестр в services/tree.py."""
from typing import Any, Dict, List, Optional

from django.template.loader import render_to_string

from .tree import ARTICLES_FLAT, ARTICLES_MAP


def get_article(article_id: Optional[str]) -> Optional[Dict[str, Any]]:
    return ARTICLES_MAP.get(article_id or "")


def get_articles_index() -> List[Dict[str, Any]]:
    """Лёгкий список для селектора быстрого перехода в шапке панели."""
    return [
        {
            "id": a["id"],
            "title": a["title"],
            "section": a["section"],
            "stub": a.get("stub", False),
        }
        for a in ARTICLES_FLAT
    ]


def get_article_payload(article: Dict[str, Any], request=None) -> Dict[str, Any]:
    idx = ARTICLES_FLAT.index(article)
    prev_a = ARTICLES_FLAT[idx - 1] if idx > 0 else None
    next_a = ARTICLES_FLAT[idx + 1] if idx + 1 < len(ARTICLES_FLAT) else None

    def brief(a):
        return {"id": a["id"], "title": a["title"]} if a else None

    return {
        "id": article["id"],
        "title": article["title"],
        "section": article["section"],
        "stub": article.get("stub", False),
        "html": render_to_string(article["template"], {"article": article}, request=request),
        "prev": brief(prev_a),
        "next": brief(next_a),
    }
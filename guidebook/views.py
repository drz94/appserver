from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .services.articles import get_article, get_article_payload, get_articles_index
from .services.tree import get_guidebook_tree


@require_GET
def index(request):
    article = get_article(request.GET.get("article", ""))
    data = {
        "title": "Справка",
        "header": "Справка",
        "version": "2.0",
        "guidebook_tree": get_guidebook_tree(),
        "guidebook_articles": get_articles_index(),
        "guidebook_urls": {
            "article": reverse("guidebook:article"),
            "tree": reverse("guidebook:tree"),
        },
        "initial": article["id"] if article else "",
        "initial_title": article["title"] if article else "Начало работы",
    }
    return render(request, "guidebook/index.html", data)


@require_GET
def article_api(request):
    """HTML статьи по id (клик по листу дерева)."""
    article = get_article(request.GET.get("id", ""))
    if not article:
        return JsonResponse({"success": False, "error": "Статья не найдена"}, status=404)
    return JsonResponse({"success": True, "article": get_article_payload(article, request)})


@require_GET
def tree_api(request):
    """Оглавление справки."""
    return JsonResponse({"success": True, "tree": get_guidebook_tree()})
"""管理后台 - 文章管理。"""
from datetime import datetime, timezone

from sanic import Blueprint, Request
from pydantic import ValidationError as PydanticValidationError

from app.api.article import publication_iso, _serialize_for_edit, _positive_query_int, _list_fields
from app.core.exceptions import NotFoundError, ValidationError
from app.core.response import success
from app.middlewares.auth import admin_required
from app.models.article import Article
from app.models.about import AboutPage
from app.schemas.featured import FeaturedArticlesIn

bp = Blueprint("admin_articles", url_prefix="")


async def _featured_data() -> dict:
    page = await AboutPage.filter(id=1).values('featured_article_ids')
    ids = (page[0]['featured_article_ids'] or []) if page else []
    articles = await Article.filter(id__in=ids).values('id', 'title', 'is_published', 'deleted_at') if ids else []
    by_id = {item['id']: {**item, 'deleted_at': item['deleted_at'].isoformat() if item['deleted_at'] else None} for item in articles}
    return {'featured_article_ids': ids, 'articles': [by_id[aid] for aid in ids if aid in by_id]}


@bp.get('/articles/featured')
@admin_required
async def get_featured_articles_admin(request: Request):
    return success(await _featured_data())


@bp.put('/articles/featured')
@admin_required
async def save_featured_articles_admin(request: Request):
    try:
        payload = FeaturedArticlesIn.model_validate(request.json)
    except PydanticValidationError as exc:
        raise ValidationError(str(exc)) from exc
    await AboutPage.update_or_create(id=1, defaults={'featured_article_ids': payload.featured_article_ids})
    return success(await _featured_data(), message='updated')


@bp.get("/articles/<aid:int>")
@admin_required
async def get_article_admin(request: Request, aid: int):
    """Read an article for editing without counting a public page view."""
    article = await Article.get_or_none(id=aid, deleted_at__isnull=True)
    if article is None:
        raise NotFoundError("article not found")
    return success(await _serialize_for_edit(article))


@bp.get("/articles")
@admin_required
async def list_all_articles(request: Request):
    """管理后台文章列表（包含未发布）。"""

    page = _positive_query_int(request.args, "page", 1)
    size = _positive_query_int(request.args, "size", 10, 100)
    q = (request.args.get("q") or "").strip()

    status = request.args.get("status", "all")
    if status not in {"all", "published", "draft", "scheduled", "trash"}:
        raise ValidationError("invalid article status")
    qs = Article.filter(deleted_at__isnull=status != "trash")
    if status == "published":
        qs = qs.filter(is_published=True)
    elif status in {"draft", "scheduled"}:
        qs = qs.filter(is_published=False, scheduled_publish_at__isnull=status == "draft")
    if q:
        qs = qs.filter(title__icontains=q)

    total = await qs.count()
    articles = (
        await qs.order_by("-created_at")
        .offset((page - 1) * size)
        .limit(size)
        .only(*_list_fields()).prefetch_related("author")
    )

    items = [
        {
            "id": a.id,
            "title": a.title,
            "slug": a.slug,
            "is_published": a.is_published,
            "scheduled_publish_at": publication_iso(a.scheduled_publish_at),
            "deleted_at": a.deleted_at.isoformat() if a.deleted_at else None,
            "view_count": a.view_count,
            "created_at": a.created_at.isoformat(),
            "author": {"id": a.author.id, "username": a.author.username},
        }
        for a in articles
    ]
    return success({"items": items, "total": total, "page": page, "size": size})


@bp.delete("/articles/<aid:int>")
@admin_required
async def delete_article_admin(request: Request, aid: int):
    """管理后台删除文章。"""

    article = await Article.get_or_none(id=aid, deleted_at__isnull=True)
    if article is None:
        raise NotFoundError("article not found")

    article.deleted_at = datetime.now(timezone.utc)
    article.scheduled_publish_at = None
    await article.save(update_fields=["deleted_at", "scheduled_publish_at", "updated_at"])
    return success(message="deleted")


@bp.post("/articles/<aid:int>/restore")
@admin_required
async def restore_article_admin(request: Request, aid: int):
    """Restore without changing publication state or retained relations."""
    article = await Article.get_or_none(id=aid, deleted_at__isnull=False)
    if article is None:
        raise NotFoundError("article not found")
    article.deleted_at = None
    await article.save(update_fields=["deleted_at", "updated_at"])
    return success(await _serialize_for_edit(article), message="restored")

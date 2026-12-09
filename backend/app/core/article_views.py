"""Realtime Redis article views with delayed, monotonic SQL persistence."""
import logging
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from redis.exceptions import RedisError

from app.core.delayed_tasks import schedule_task_once
from app.core.redis import get_redis
from app.models.article import Article
from app.models.article_daily_views import ArticleDailyViews


logger = logging.getLogger(__name__)
_PERSIST_TASK = "app.tasks.article_views.persist_article_views"
_VIEW_CACHE_TTL_SECONDS = 90 * 86400
READING_ZONE = ZoneInfo("Asia/Shanghai")

# Each visit reconciles with its DB snapshot before incrementing. The script is
# atomic even when concurrent requests all start with an empty/stale cache.
_INCREMENT_VIEWS = """
local key = KEYS[1]
local base = tonumber(ARGV[1])
redis.call('SET', key, ARGV[1], 'NX')
local current = tonumber(redis.call('GET', key))
if not current or current < base then
    redis.call('SET', key, ARGV[1])
end
local total = redis.call('INCR', key)
redis.call('EXPIRE', key, ARGV[2])
local entry = redis.call('HGET', KEYS[2], ARGV[3])
local generation, count = ARGV[4], 0
if entry then
    generation, count = string.match(entry, '^(%x+):(%d+)$')
end
redis.call('HSET', KEYS[2], ARGV[3], generation .. ':' .. (count + 1))
redis.call('EXPIRE', KEYS[2], ARGV[2])
return total
"""

_REMOVE_FLUSHED_DAY = """
if redis.call('HGET', KEYS[1], ARGV[1]) == ARGV[2] then
    return redis.call('HDEL', KEYS[1], ARGV[1])
end
return 0
"""


async def record_article_view(article: Article) -> int:
    """Return the realtime total; Redis failures leave the DB count unchanged."""
    try:
        redis = get_redis()
        total = int(await redis.eval(
            _INCREMENT_VIEWS, 2, f"article:views:{article.id}", f"article:daily-views:{article.id}",
            article.view_count, _VIEW_CACHE_TTL_SECONDS, datetime.now(READING_ZONE).date().isoformat(),
            uuid4().hex,
        ))
    except (RedisError, RuntimeError) as exc:
        logger.warning("Article view counter unavailable (%s)", type(exc).__name__)
        return article.view_count

    try:
        await schedule_task_once(
            _PERSIST_TASK, str(article.id), 120, args=[article.id], redis_client=redis,
        )
    except Exception as exc:
        # Keep the incremented total. A later visit can retry publishing if the
        # scheduler could not create this window; do not fail the public read.
        logger.warning("Article view persistence scheduling failed (%s)", type(exc).__name__)
    return total


async def persist_article_views(article_id: int, redis_client) -> dict:
    """Write cumulative and daily snapshots without decreasing SQL views.

    The caller owns ORM and Redis lifecycles. Increments after this read remain
    in Redis until a later independent request schedules another persistence.
    """
    raw_total = await redis_client.get(f"article:views:{article_id}")
    if raw_total is None:
        return {"article_id": article_id, "view_count": None, "updated": False}
    snapshot = int(raw_total)
    updated = await Article.filter(id=article_id, view_count__lt=snapshot).update(
        view_count=snapshot,
    )
    daily_key = f"article:daily-views:{article_id}"
    entries = await redis_client.hgetall(daily_key)
    if entries and (updated or await Article.filter(id=article_id).exists()):
        today = datetime.now(READING_ZONE).date()
        for day_value, entry in entries.items():
            day = date.fromisoformat(day_value)
            generation, raw_count = entry.split(":")
            count = int(raw_count)
            row, created = await ArticleDailyViews.get_or_create(
                article_id=article_id, day=day, generation=generation, defaults={"views": count},
            )
            if not created:
                await ArticleDailyViews.filter(id=row.id, views__lt=count).update(views=count)
            # Today's counter stays in Redis. Old fields are only removed if a
            # concurrent request has not changed the snapshot we just saved.
            if day < today:
                await redis_client.eval(_REMOVE_FLUSHED_DAY, 1, daily_key, day_value, entry)
    return {"article_id": article_id, "view_count": snapshot, "updated": bool(updated)}

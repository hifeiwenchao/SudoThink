"""Calendar-based reading statistics for the admin dashboard."""
from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone

from tortoise.expressions import Case, When
from tortoise.functions import Count, Sum

from app.core.article_views import READING_ZONE
from app.core.exceptions import ValidationError
from app.core.request_log_retention import database_time
from app.models.article_daily_views import ArticleDailyViews
from app.models.comment import Comment


def period_starts(period: str, today: date) -> list[date]:
    if period == "day":
        return [today - timedelta(days=offset) for offset in reversed(range(14))]
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return [monday - timedelta(weeks=offset) for offset in reversed(range(8))]
    if period == "month":
        index = today.year * 12 + today.month - 1
        return [date(month // 12, month % 12 + 1, 1) for month in range(index - 11, index + 1)]
    raise ValidationError("统计周期须为 day、week 或 month")


def midnight(day: date) -> datetime:
    return database_time(datetime.combine(day, time.min, tzinfo=READING_ZONE).astimezone(timezone.utc))


async def reading_statistics(period: str, *, today: date | None = None) -> dict:
    today = today or datetime.now(READING_ZONE).date()
    starts = period_starts(period, today)
    end = today + timedelta(days=1)
    points = [{"start": day.isoformat(), "views": 0, "comments": 0} for day in starts]
    views = ArticleDailyViews.filter(article__deleted_at__isnull=True, day__gte=starts[0], day__lt=end)
    comments = Comment.filter(
        article__deleted_at__isnull=True, created_at__gte=midnight(starts[0]), created_at__lt=midnight(end),
    )
    by_day = await views.annotate(total=Sum("views")).group_by("day").values_list("day", "total")
    for day, total in by_day:
        points[bisect_right(starts, day) - 1]["views"] += int(total)

    bucket = Case(*(When(created_at__lt=midnight(day), then=index)
                    for index, day in enumerate(starts[1:])), default=len(starts) - 1)
    by_period = await comments.order_by().annotate(bucket=bucket, total=Count("id")).group_by(
        "bucket"
    ).values_list("bucket", "total")
    for index, count in by_period:
        points[index]["comments"] = count

    top = await views.annotate(total=Sum("views")).group_by("article_id", "article__title").order_by(
        "-total", "article_id"
    ).limit(10).values("article_id", "article__title", "total")
    top_ids = [row["article_id"] for row in top]
    comment_counts = dict(await comments.filter(article_id__in=top_ids).order_by().annotate(
        total=Count("id")
    ).group_by("article_id").values_list("article_id", "total")) if top_ids else {}
    return {
        "period": period, "through": today.isoformat(), "points": points,
        "views": sum(p["views"] for p in points), "comments": sum(p["comments"] for p in points),
        "top_articles": [
            {"id": row["article_id"], "title": row["article__title"], "views": int(row["total"]),
             "comments": comment_counts.get(row["article_id"], 0)} for row in top
        ],
    }

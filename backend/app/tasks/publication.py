"""Release scheduled drafts using a single conditional database update."""
from datetime import datetime, timezone

from app.celery_app import celery_app
from app.celery_runtime import run_with_worker_resources


async def publish_due(now: datetime) -> int:
    from tortoise.expressions import F
    from tortoise.functions import Coalesce

    from app.models.article import Article

    return await Article.filter(
        scheduled_publish_at__lte=now, is_published=False, deleted_at__isnull=True,
    ).update(
        published_at=Coalesce("published_at", F("scheduled_publish_at")),
        scheduled_publish_at=None, is_published=True, updated_at=now,
    )


@celery_app.task(name="app.tasks.publication.publish_due_articles", ignore_result=True)
def publish_due_articles() -> int:
    async def run(_redis):
        return await publish_due(datetime.now(timezone.utc))

    return run_with_worker_resources(run)

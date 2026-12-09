"""Exercise scheduling through editor APIs and the due-task database operation."""
from datetime import datetime, timedelta, timezone
import unittest

from tests import test_site_content as fixtures

from app.api import article
from app.api.admin import articles as admin
from app.core.exceptions import ValidationError
from app.models.article import Article
from app.tasks.publication import publish_due, publish_due_articles


class ArticleScheduleTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.SiteContentTests.asyncSetUp
    asyncTearDown = fixtures.SiteContentTests.asyncTearDown
    request = fixtures.SiteContentTests.request
    data = fixtures.SiteContentTests.data

    def test_mysql_timezone_less_publication_dates_round_trip_as_utc(self):
        stored = datetime(2030, 2, 1, 3, 0)
        self.assertEqual(article.publication_iso(stored), "2030-02-01T03:00:00+00:00")

    async def create(self, at, **options):
        return self.data(await article.create_article(self.request(self.admin, {
            "title": "文章", "content": "内容", "scheduled_publish_at": at.isoformat(), **options,
        })))

    async def test_beat_releases_only_due_drafts_once_and_preserves_display_date(self):
        first = datetime.now(timezone.utc) + timedelta(hours=1)
        later = first + timedelta(days=1)
        first_row = await self.create(first)
        display = first - timedelta(days=12)
        second_row = await self.create(first, published_at=display.isoformat())
        third_row = await self.create(later)
        self.assertFalse(first_row["is_published"])
        self.assertEqual(first_row["scheduled_publish_at"], first.isoformat())
        req = self.request(self.admin)
        req.args = {"status": "scheduled"}
        self.assertEqual(self.data(await admin.list_all_articles(req))["total"], 3)
        req.args = {}
        self.assertEqual(self.data(await article.list_articles(req))["total"], 0)
        self.assertEqual(await publish_due(first - timedelta(seconds=1)), 0)
        self.assertEqual(await publish_due(first), 2)
        self.assertEqual(await publish_due(first), 0)
        self.assertEqual(self.data(await article.list_articles(req))["total"], 2)
        self.assertIsNone((await Article.get(id=first_row["id"])).scheduled_publish_at)
        self.assertEqual((await Article.get(id=first_row["id"])).published_at, first)
        self.assertEqual((await Article.get(id=second_row["id"])).published_at, display)
        self.assertFalse((await Article.get(id=third_row["id"])).is_published)
        self.assertIn(publish_due_articles.name, {
            entry["task"] for entry in publish_due_articles.app.conf.beat_schedule.values()
        })

    async def test_edit_cancel_reschedule_and_trash(self):
        initial = datetime.now(timezone.utc) + timedelta(minutes=5)
        later = initial + timedelta(days=1)
        row = await self.create(initial)
        aid = row["id"]
        for changes, expected in (({"title": "Updated"}, initial), ({"scheduled_publish_at": later.isoformat()}, later),
                                  ({"scheduled_publish_at": None}, None)):
            changed = self.data(await article.update_article(self.request(self.admin, changes), aid))
            self.assertEqual(changed["scheduled_publish_at"], expected.isoformat() if expected else None)
        self.assertEqual(await publish_due(later), 0)
        await article.update_article(self.request(self.admin, {"scheduled_publish_at": initial.isoformat()}), aid)
        await admin.delete_article_admin(self.request(self.admin), aid)
        self.assertEqual(await publish_due(later), 0)
        await admin.restore_article_admin(self.request(self.admin), aid)
        self.assertEqual(await publish_due(later), 0)
        self.assertFalse((await Article.get(id=aid)).is_published)

    async def test_rejects_past_or_conflicting_schedule_and_supports_immediate_publish(self):
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        with self.assertRaises(ValidationError):
            await self.create(later, is_published=True)
        with self.assertRaises(ValidationError):
            await self.create(later - timedelta(days=1))
        row = await self.create(later)
        published = self.data(await article.update_article(self.request(self.admin, {"is_published": True}), row["id"]))
        self.assertTrue(published["is_published"])
        self.assertIsNone(published["scheduled_publish_at"])
        with self.assertRaises(ValidationError):
            await article.update_article(self.request(self.admin, {"scheduled_publish_at": later.isoformat()}), row["id"])

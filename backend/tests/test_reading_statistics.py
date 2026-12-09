"""Exercise calendar boundaries, totals and ranking using real SQL."""
import os
import unittest
from datetime import date, datetime, timezone

os.environ.setdefault("JWT_SECRET", "article-view-tests-only-32-byte-secret")

from tortoise import Tortoise

from app.core.exceptions import ValidationError
from app.core.reading_statistics import reading_statistics
from app.models import Article, ArticleDailyViews, Comment, User


class ReadingStatisticsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await Tortoise.init(db_url="sqlite://:memory:", modules={"models": ["app.models"]}, use_tz=True)
        await Tortoise.generate_schemas()
        self.author = await User.create(username="a", email="a@example.com", password_hash="x")

    async def asyncTearDown(self):
        await Tortoise.close_connections()

    async def test_windows_ranking_and_timezone(self):
        first = await Article.create(title="First", slug="first", content="", author=self.author, view_count=900)
        second = await Article.create(title="Second", slug="second", content="", author=self.author)
        removed = await Article.create(title="Removed", slug="removed", content="", author=self.author,
                                       deleted_at=datetime.now(timezone.utc))
        for article, day, generation, count in [
            (first, date(2025, 12, 31), "a", 3), (first, date(2026, 1, 1), "b", 4),
            (second, date(2026, 1, 1), "a", 9), (removed, date(2026, 1, 1), "a", 15),
            (second, date(2025, 3, 1), "a", 1),
        ]:
            await ArticleDailyViews.create(article=article, day=day, generation=generation, views=count)
        # 16:00 UTC is midnight in Shanghai, including on New Year's Day.
        for hour in (15, 16):
            comment = await Comment.create(article=first, content="Hello")
            await Comment.filter(id=comment.id).update(created_at=datetime(2025, 12, 31, hour, tzinfo=timezone.utc))
        today = date(2026, 1, 1)
        result = await reading_statistics("day", today=today)
        self.assertEqual([p["views"] for p in result["points"][-2:]], [3, 13])
        self.assertEqual([p["comments"] for p in result["points"][-2:]], [1, 1])
        self.assertEqual(result["views"], 16)
        self.assertEqual(result["top_articles"], [{"id": second.id, "title": "Second", "views": 9, "comments": 0},
                                                 {"id": first.id, "title": "First", "views": 7, "comments": 2}])
        weeks = (await reading_statistics("week", today=today))["points"]
        self.assertEqual(len(weeks), 8)
        self.assertEqual(weeks[-1], {"start": "2025-12-29", "views": 16, "comments": 2})
        months = (await reading_statistics("month", today=today))["points"]
        self.assertEqual(len(months), 12)
        self.assertEqual(months[1]["views"], 1)
        self.assertEqual(months[-1], {"start": "2026-01-01", "views": 13, "comments": 1})
        with self.assertRaises(ValidationError):
            await reading_statistics("invalid")

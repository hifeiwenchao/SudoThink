import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from tests import test_article_visibility as fixtures
from app.api.article import list_articles
from app.models.category import Category
from app.models.tag import Tag


class ArticleSearchTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ArticleVisibilityTests.asyncSetUp
    asyncTearDown = fixtures.ArticleVisibilityTests.asyncTearDown

    async def search(self, q, **filters):
        response = await list_articles(SimpleNamespace(args={"q": q, **filters}))
        return json.loads(response.body)["data"]

    async def test_searches_public_fields_and_visible_text(self):
        article = self.published
        article.content = '<p>工具 &amp; <strong>方案</strong>。</p><script>hidden</script>'
        article.summary = "数据库笔记"
        article.category = await Category.create(name="分类甲", slug="cat")
        await article.save()
        for q in ("published", "库笔", "类甲", "工具 & 方案"):
            with self.subTest(q=q):
                result = await self.search(q)
                self.assertEqual([item["id"] for item in result["items"]], [article.id])
        item = (await self.search("方案"))["items"][0]
        self.assertIn("工具 & 方案", item["search_excerpt"])
        self.assertNotIn("content", item)
        self.assertNotIn("search_text", item)
        for q in ("script", "hidden", "Private", "strong"):
            self.assertEqual((await self.search(q))["total"], 0)
        article.content = "新正文"
        await article.save(update_fields=["content"])
        self.assertEqual((await self.search("方案"))["total"], 0)
        self.assertEqual((await self.search("新正文"))["total"], 1)
        article.deleted_at = datetime.now(timezone.utc)
        await article.save(update_fields=["deleted_at"])
        self.assertEqual((await self.search("新正文"))["total"], 0)

    async def test_matching_tags_count_each_article_once_and_respect_filters(self):
        one = await Tag.create(name="云服务", slug="cloud")
        two = await Tag.create(name="云工具", slug="tools")
        other = await Tag.create(name="独立", slug="other")
        await self.published.tags.add(one, two, other)
        result = await self.search("云", tag_id=str(other.id), size="1")
        self.assertEqual(result["total"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertFalse((await self.search("云", size="1", page="2"))["items"])

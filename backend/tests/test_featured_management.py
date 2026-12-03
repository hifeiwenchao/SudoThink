import unittest
from importlib import import_module
from datetime import datetime, timezone

from app.core.exceptions import ForbiddenError, ValidationError
from app.models.about import AboutPage
from app.models.article import Article
from tests import test_site_content as fixtures


class FeaturedManagementTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.SiteContentTests.asyncSetUp
    asyncTearDown = fixtures.SiteContentTests.asyncTearDown
    request = fixtures.SiteContentTests.request
    data = fixtures.SiteContentTests.data

    def handler(self, name):
        handler = getattr(import_module('app.api.admin.articles'), name, None)
        self.assertIsNotNone(handler, 'article management needs an independent featured endpoint')
        return handler

    async def test_featured_save_is_independent_from_about_fields(self):
        get = self.handler('get_featured_articles_admin')
        save = self.handler('save_featured_articles_admin')
        self.assertEqual(self.data(await get(self.request(self.admin))), {'featured_article_ids': [], 'articles': []})
        await AboutPage.create(id=1, title='Author', content='New biography', current_projects=[{'name': 'Research'}])
        data = self.data(await save(self.request(self.admin, {'featured_article_ids': [3, 2]})))
        self.assertEqual(data['featured_article_ids'], [3, 2])
        page = await AboutPage.get(id=1)
        self.assertEqual((page.title, page.content, page.current_projects), ('Author', 'New biography', [{'name': 'Research'}]))
        await save(self.request(self.admin, {'featured_article_ids': []}))
        self.assertEqual((await AboutPage.get(id=1)).featured_article_ids, [])

    async def test_featured_admin_permissions_and_input(self):
        get = self.handler('get_featured_articles_admin')
        save = self.handler('save_featured_articles_admin')
        with self.assertRaises(ForbiddenError):
            await get(self.request(self.reader))
        with self.assertRaises(ForbiddenError):
            await save(self.request(self.reader, {'featured_article_ids': []}))
        for payload in ({}, {'featured_article_ids': [1, 1]}, {'featured_article_ids': [True]}, {'featured_article_ids': list(range(1, 7))}, {'featured_article_ids': [], 'title': 'Overwrite'}):
            with self.subTest(payload=payload), self.assertRaises(ValidationError):
                await save(self.request(self.admin, payload))

    async def test_saved_articles_return_titles_even_when_no_longer_public(self):
        first = await Article.create(title='Draft', slug='draft', content='Body', author=self.admin)
        second = await Article.create(title='Trash', slug='trash', content='Body', author=self.admin,
                                      is_published=True, deleted_at=datetime.now(timezone.utc))
        save = self.handler('save_featured_articles_admin')
        data = self.data(await save(self.request(self.admin, {'featured_article_ids': [second.id, first.id]})))
        self.assertEqual([item['title'] for item in data['articles']], ['Trash', 'Draft'])
        self.assertIsNotNone(data['articles'][0]['deleted_at'])
        self.assertFalse(data['articles'][1]['is_published'])
        from app.api.about import get_about_sidebar
        self.assertEqual(self.data(await get_about_sidebar(self.request()))['featured_articles'], [])

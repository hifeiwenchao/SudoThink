"""Migration protocol tests: checkpoint successful steps and release the MySQL session lock."""
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.core import migrations


class MigrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.completed = []
        self.cursor = MagicMock()
        self.cursor.fetchone = AsyncMock(return_value=(1,))
        self.cursor.fetchall = AsyncMock(side_effect=lambda: [(value,) for value in self.completed])

        async def execute(sql, params=None):
            if sql.startswith("INSERT"):
                self.completed.append(params[0])
        self.cursor.execute = AsyncMock(side_effect=execute)

        @asynccontextmanager
        async def cursor():
            yield self.cursor

        @asynccontextmanager
        async def session():
            yield SimpleNamespace(cursor=cursor)

        db = SimpleNamespace(capabilities=SimpleNamespace(dialect="mysql"), acquire_connection=session)
        self.enterContext(patch.object(migrations, "connections", SimpleNamespace(get=lambda name: db)))

    async def test_resume_starts_at_failed_step_then_skips_all_completed_versions(self):
        first = AsyncMock()
        second = AsyncMock(side_effect=[RuntimeError("interrupted backfill"), None])
        third = AsyncMock()
        with patch.object(migrations, "MIGRATIONS", (("first", first), ("second", second), ("third", third))):
            with self.assertRaisesRegex(RuntimeError, "interrupted backfill"):
                await migrations.migrate()
            self.assertEqual(self.completed, ["first"])
            self.assertIn("RELEASE_LOCK", self.cursor.execute.await_args.args[0])
            self.assertEqual(await migrations.migrate(), ["second", "third"])
            self.assertEqual(await migrations.migrate(), [])

        self.assertEqual(self.completed, ["first", "second", "third"])
        self.assertEqual([step.await_count for step in (first, second, third)], [1, 2, 1])

    async def test_lock_timeout_does_not_start_migration(self):
        self.cursor.fetchone.return_value = (0,)
        step = AsyncMock()
        with patch.object(migrations, "MIGRATIONS", (("first", step),)):
            with self.assertRaises(RuntimeError):
                await migrations.migrate()
        step.assert_not_awaited()
        self.cursor.execute.assert_awaited_once()

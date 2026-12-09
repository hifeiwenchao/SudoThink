"""Ordered MySQL upgrades shared by first installations and existing sites."""
from tortoise import connections

from app.core.schema import upgrade_site_content_schema

# Applied steps are immutable. Append future schema changes, including backfills,
# in deployment order. Each step must tolerate resuming after a partial MySQL DDL.
MIGRATIONS = (
    ("0001_site_content", upgrade_site_content_schema),
)


async def migrate() -> list[str]:
    db = connections.get("default")
    if db.capabilities.dialect != "mysql":
        raise RuntimeError("站点内容升级仅支持 MySQL")
    applied = []
    # MySQL advisory locks belong to a physical session, not a pool or transaction.
    async with db.acquire_connection() as session, session.cursor() as cursor:
        await cursor.execute("SELECT GET_LOCK(SHA2(CONCAT(DATABASE(), ':sudothink:migrate'), 256), 30)")
        if (await cursor.fetchone())[0] != 1:
            raise RuntimeError("数据库升级正在运行，请稍后重试")
        try:
            await cursor.execute(
                "CREATE TABLE IF NOT EXISTS sudothink_schema_migrations ("
                "version VARCHAR(96) PRIMARY KEY, applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            await cursor.execute("SELECT version FROM sudothink_schema_migrations")
            completed = {row[0] for row in await cursor.fetchall()}
            for version, upgrade in MIGRATIONS:
                if version in completed:
                    continue
                await upgrade()
                await cursor.execute("INSERT INTO sudothink_schema_migrations (version) VALUES (%s)", (version,))
                applied.append(version)
        finally:
            await cursor.execute("SELECT RELEASE_LOCK(SHA2(CONCAT(DATABASE(), ':sudothink:migrate'), 256))")
    return applied

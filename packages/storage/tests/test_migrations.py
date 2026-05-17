import pytest
import aiosqlite

from replay.storage.migrations import run_migrations, MIGRATIONS


async def test_migrations_run_on_empty_db(tmp_path) -> None:
    db_path = tmp_path / "mig.db"
    async with aiosqlite.connect(str(db_path)) as conn:
        await run_migrations(conn)
        cursor = await conn.execute("SELECT MAX(version) FROM schema_version")
        row = await cursor.fetchone()
        assert row[0] == len(MIGRATIONS) - 1


async def test_migrations_idempotent(tmp_path) -> None:
    db_path = tmp_path / "mig.db"
    async with aiosqlite.connect(str(db_path)) as conn:
        await run_migrations(conn)
        await run_migrations(conn)  # second run should be a no-op
        cursor = await conn.execute("SELECT COUNT(*) FROM schema_version")
        row = await cursor.fetchone()
        assert row[0] == len(MIGRATIONS)


async def test_tables_created(tmp_path) -> None:
    db_path = tmp_path / "mig.db"
    async with aiosqlite.connect(str(db_path)) as conn:
        await run_migrations(conn)
        cursor = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = {row[0] for row in await cursor.fetchall()}
        for expected in ("traces", "spans", "raw_events", "schema_version"):
            assert expected in tables, f"Missing table: {expected}"

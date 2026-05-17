from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import aiosqlite

_Migration = Callable[[aiosqlite.Connection], Awaitable[None]]


async def _v0_initial_schema(conn: aiosqlite.Connection) -> None:
    await conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS traces (
            id              TEXT PRIMARY KEY,
            root_span_id    TEXT NOT NULL,
            metadata        TEXT NOT NULL,
            created_at      TEXT NOT NULL,
            updated_at      TEXT NOT NULL,
            schema_version  TEXT NOT NULL DEFAULT '1.0'
        );

        CREATE TABLE IF NOT EXISTS spans (
            id              TEXT PRIMARY KEY,
            trace_id        TEXT NOT NULL REFERENCES traces(id) ON DELETE CASCADE,
            parent_span_id  TEXT,
            name            TEXT NOT NULL,
            kind            TEXT NOT NULL,
            start_time      TEXT NOT NULL,
            end_time        TEXT,
            status          TEXT NOT NULL,
            status_message  TEXT,
            attributes      TEXT NOT NULL,
            events          TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_spans_trace_id ON spans(trace_id);

        CREATE TABLE IF NOT EXISTS raw_events (
            id          TEXT PRIMARY KEY,
            trace_id    TEXT NOT NULL,
            span_id     TEXT NOT NULL,
            event_type  TEXT NOT NULL,
            payload     TEXT NOT NULL,
            timestamp   TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_raw_events_trace_id ON raw_events(trace_id);
        CREATE INDEX IF NOT EXISTS idx_raw_events_span_id  ON raw_events(span_id);
        """
    )


async def _v1_drop_raw_events_fk(conn: aiosqlite.Connection) -> None:
    """Replace raw_events table to remove the FK constraint on trace_id.

    raw_events is an append-first event log; events can arrive before their
    parent trace is flushed, so the FK was too strict.
    """
    await conn.execute("PRAGMA foreign_keys = OFF")
    await conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS raw_events_v1 (
            id          TEXT PRIMARY KEY,
            trace_id    TEXT NOT NULL,
            span_id     TEXT NOT NULL,
            event_type  TEXT NOT NULL,
            payload     TEXT NOT NULL,
            timestamp   TEXT NOT NULL
        );

        INSERT OR IGNORE INTO raw_events_v1 SELECT * FROM raw_events;

        DROP TABLE raw_events;

        ALTER TABLE raw_events_v1 RENAME TO raw_events;

        CREATE INDEX IF NOT EXISTS idx_raw_events_trace_id ON raw_events(trace_id);
        CREATE INDEX IF NOT EXISTS idx_raw_events_span_id  ON raw_events(span_id);
        """
    )
    await conn.execute("PRAGMA foreign_keys = ON")


MIGRATIONS: list[_Migration] = [
    _v0_initial_schema,
    _v1_drop_raw_events_fk,
]


async def run_migrations(conn: aiosqlite.Connection) -> None:
    """Apply any pending migrations in order, using schema_version as the cursor."""
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version     INTEGER PRIMARY KEY,
            applied_at  TEXT NOT NULL
        )
        """
    )
    await conn.commit()

    cursor = await conn.execute("SELECT COALESCE(MAX(version), -1) FROM schema_version")
    row = await cursor.fetchone()
    current: int = row[0] if row else -1

    for version, migration in enumerate(MIGRATIONS):
        if version <= current:
            continue
        await migration(conn)
        now = datetime.now(UTC).isoformat()
        await conn.execute(
            "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
            (version, now),
        )
        await conn.commit()

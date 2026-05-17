"""SQLite storage backend — the default local storage for the Replay SDK."""

from __future__ import annotations

from pathlib import Path

import aiosqlite

from replay.core.events import BaseEvent
from replay.core.exceptions import StorageError
from replay.core.models import Trace
from replay.storage.base import StorageBackend
from replay.storage.migrations import run_migrations
from replay.storage.serialization import (
    event_to_row,
    row_to_event,
    rows_to_trace,
    trace_to_rows,
)


class SQLiteBackend(StorageBackend):
    """Async SQLite storage backend with WAL mode and automatic migrations.

    Usage::

        async with SQLiteBackend("replay.db") as backend:
            await backend.save_trace(trace)
            trace = await backend.get_trace(trace_id)
    """

    def __init__(self, db_path: str | Path = "replay.db") -> None:
        self._db_path = str(db_path)
        self._conn: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        self._conn.row_factory = aiosqlite.Row
        # Enable WAL for concurrent readers + writers
        await self._conn.execute("PRAGMA journal_mode=WAL")
        # Enforce FK constraints
        await self._conn.execute("PRAGMA foreign_keys=ON")
        await self._conn.commit()
        await run_migrations(self._conn)

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def _db(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise StorageError(
                "Backend not initialized. Use 'async with SQLiteBackend(...)'."
            )
        return self._conn

    async def save_trace(self, trace: Trace) -> None:
        trace_row, span_rows = trace_to_rows(trace)
        try:
            await self._db.execute(
                """
                INSERT INTO traces
                    (id, root_span_id, metadata, created_at, updated_at, schema_version)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    root_span_id   = excluded.root_span_id,
                    metadata       = excluded.metadata,
                    updated_at     = excluded.updated_at,
                    schema_version = excluded.schema_version
                """,
                trace_row,
            )
            # Upsert all spans
            await self._db.executemany(
                """
                INSERT INTO spans
                    (id, trace_id, parent_span_id, name, kind, start_time, end_time,
                     status, status_message, attributes, events)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    end_time       = excluded.end_time,
                    status         = excluded.status,
                    status_message = excluded.status_message,
                    attributes     = excluded.attributes,
                    events         = excluded.events
                """,
                span_rows,
            )
            await self._db.commit()
        except Exception as exc:
            await self._db.rollback()
            raise StorageError(f"Failed to save trace {trace.id!r}: {exc}") from exc

    async def get_trace(self, trace_id: str) -> Trace | None:
        cursor = await self._db.execute(
            "SELECT id, root_span_id, metadata, created_at, updated_at, schema_version "
            "FROM traces WHERE id = ?",
            (trace_id,),
        )
        trace_row = await cursor.fetchone()
        if trace_row is None:
            return None

        span_cursor = await self._db.execute(
            "SELECT id, trace_id, parent_span_id, name, kind, start_time, end_time, "
            "status, status_message, attributes, events FROM spans WHERE trace_id = ?",
            (trace_id,),
        )
        span_rows = await span_cursor.fetchall()
        return rows_to_trace(trace_row, list(span_rows))

    async def list_traces(
        self,
        limit: int = 50,
        offset: int = 0,
        service_name: str | None = None,
    ) -> list[Trace]:
        if service_name:
            cursor = await self._db.execute(
                "SELECT id, root_span_id, metadata,"
                " created_at, updated_at, schema_version"
                " FROM traces"
                " WHERE json_extract(metadata, '$.service_name') = ?"
                " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (service_name, limit, offset),
            )
        else:
            cursor = await self._db.execute(
                "SELECT id, root_span_id, metadata,"
                " created_at, updated_at, schema_version"
                " FROM traces"
                " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
        trace_rows = await cursor.fetchall()
        traces: list[Trace] = []
        for row in trace_rows:
            trace = await self.get_trace(row[0])
            if trace:
                traces.append(trace)
        return traces

    async def delete_trace(self, trace_id: str) -> bool:
        cursor = await self._db.execute("DELETE FROM traces WHERE id = ?", (trace_id,))
        await self._db.commit()
        return (cursor.rowcount or 0) > 0

    async def count_traces(self) -> int:
        cursor = await self._db.execute("SELECT COUNT(*) FROM traces")
        row = await cursor.fetchone()
        return row[0] if row else 0

    async def save_event(self, event: BaseEvent) -> None:
        try:
            await self._db.execute(
                "INSERT INTO raw_events"
                " (id, trace_id, span_id, event_type, payload, timestamp)"
                " VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(id) DO NOTHING",
                event_to_row(event),
            )
            await self._db.commit()
        except Exception as exc:
            raise StorageError(f"Failed to save event {event.id!r}: {exc}") from exc

    async def get_events(
        self,
        trace_id: str,
        span_id: str | None = None,
    ) -> list[BaseEvent]:
        if span_id:
            cursor = await self._db.execute(
                "SELECT id, trace_id, span_id, event_type, payload, timestamp "
                "FROM raw_events WHERE trace_id = ? AND span_id = ? ORDER BY timestamp",
                (trace_id, span_id),
            )
        else:
            cursor = await self._db.execute(
                "SELECT id, trace_id, span_id, event_type, payload, timestamp "
                "FROM raw_events WHERE trace_id = ? ORDER BY timestamp",
                (trace_id,),
            )
        rows = await cursor.fetchall()
        return [row_to_event(r) for r in rows]

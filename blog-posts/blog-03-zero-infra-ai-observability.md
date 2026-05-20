# Zero-Infrastructure Observability for AI Systems: SQLite, WAL Mode, and Async Python

*How I built a production-grade tracing backend that starts local, stays fast, and scales to a real observability platform — without a single external service.*

---

The standard advice for adding observability to your AI system goes like this: set up Jaeger or Honeycomb, deploy a collector, configure exporters, wire up the OTel SDK, add a sidecar container, manage retention policies, and pay $50–$500/month before you have a single real user.

I ignored that advice and built a zero-infrastructure tracing stack instead. SQLite as the trace store. `aiosqlite` for async access. A `BatchSpanProcessor` that keeps the hot path free of I/O. A `StorageBackend` abstraction that lets you swap in Postgres or ClickHouse later.

The system is now in production and handles all the tracing needs of the AI Runtime Replay SDK — 109 tests passing, zero external services required.

---

## Why SQLite for Traces?

The conventional wisdom is that SQLite doesn't belong in production. That's often wrong, and it's particularly wrong for trace data.

Trace writes have a specific access pattern:
- **Writes are append-only.** You never update a span after it's finalized.
- **Reads are sparse.** You query by `trace_id` (a point lookup), not by aggregating billions of rows.
- **Concurrency is low.** For most AI development workloads, you have one writer (the trace SDK) and occasional readers (CLI, dashboard, debugger).

SQLite's WAL (Write-Ahead Logging) mode is designed for exactly this pattern:

```sql
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;
```

In WAL mode, writers and readers don't block each other. The writer appends to the WAL file; readers read from the main database file. This gives you:
- **Concurrent readers** — as many as you want
- **One concurrent writer** — no queue, no lock contention for typical workloads
- **No network round-trip** — the database is a local file

For the development and early-production use case, SQLite beats Postgres on every dimension that matters: setup time (zero), operational complexity (zero), latency (sub-millisecond), cost (zero).

---

## The Storage Abstraction

Before diving into the SQLite implementation, let me show the interface it satisfies:

```python
from abc import ABC, abstractmethod
from typing import Self
from replay.core.models import Span, Trace
from replay.core.events import BaseEvent

class StorageBackend(ABC):
    """Abstract storage contract — swap SQLite for any backend."""

    @abstractmethod
    async def initialize(self) -> None:
        """Set up schema, run migrations, enable WAL mode."""

    @abstractmethod
    async def save_trace(self, trace: Trace) -> None: ...

    @abstractmethod
    async def get_trace(self, trace_id: str) -> Trace | None: ...

    @abstractmethod
    async def list_traces(
        self,
        limit: int = 20,
        offset: int = 0,
        service_name: str | None = None,
    ) -> list[Trace]: ...

    @abstractmethod
    async def save_event(self, event: BaseEvent) -> None: ...

    @abstractmethod
    async def get_events(
        self,
        trace_id: str,
        span_id: str | None = None,
    ) -> list[BaseEvent]: ...

    @abstractmethod
    async def delete_trace(self, trace_id: str) -> bool: ...

    @abstractmethod
    async def close(self) -> None: ...

    async def __aenter__(self) -> Self:
        await self.initialize()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()
```

The `Self` return type on `__aenter__` is essential — without it, `async with SQLiteBackend(...) as b:` gives mypy a `StorageBackend` instead of a `SQLiteBackend`, and you lose access to any SQLite-specific methods.

Swapping the backend later is mechanical: implement `StorageBackend`, wire it into `ReplayClient`, done. The entire upper stack — tracing, SDK, replay engine, CLI — is unaffected.

---

## aiosqlite: Async SQLite Without the Footguns

`aiosqlite` wraps SQLite's synchronous C library in an asyncio-compatible interface. Each connection runs in a background thread; calls are dispatched via a queue and awaited with `asyncio.Future`.

The connection lifecycle:

```python
import aiosqlite

class SQLiteBackend(StorageBackend):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        # WAL mode: writers don't block readers
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA synchronous=NORMAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.row_factory = aiosqlite.Row
        await self._run_migrations()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None
```

A key design decision: **one connection per backend instance**. This is correct for the use case — the backend is a singleton initialized at startup and closed at shutdown. There's no connection pool needed because SQLite's WAL mode handles concurrent reads, and the asyncio event loop serializes writes.

The anti-pattern to avoid: creating a new `aiosqlite.connect()` on every query. Each connection open/close has overhead (file lock acquisition, WAL initialization), and you lose the PRAGMA settings you set on the original connection.

---

## The Migration System

Schema evolution is a first-class concern. New Python code must work with old databases on disk.

```python
from collections.abc import Callable, Coroutine
from typing import Any
import aiosqlite

_Migration = Callable[[aiosqlite.Connection], Coroutine[Any, Any, None]]

async def _v0_initial_schema(conn: aiosqlite.Connection) -> None:
    await conn.executescript("""
        CREATE TABLE IF NOT EXISTS traces (
            id             TEXT PRIMARY KEY,
            root_span_id   TEXT NOT NULL,
            metadata       TEXT NOT NULL,
            created_at     TEXT NOT NULL,
            updated_at     TEXT NOT NULL,
            schema_version TEXT NOT NULL DEFAULT '1.0'
        );
        CREATE TABLE IF NOT EXISTS spans (
            id             TEXT PRIMARY KEY,
            trace_id       TEXT NOT NULL REFERENCES traces(id),
            ...
        );
        CREATE TABLE IF NOT EXISTS raw_events (
            id         TEXT PRIMARY KEY,
            trace_id   TEXT NOT NULL,
            span_id    TEXT NOT NULL,
            event_type TEXT NOT NULL,
            payload    TEXT NOT NULL,
            timestamp  TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS schema_version (
            version    INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );
    """)

async def _v1_drop_raw_events_fk(conn: aiosqlite.Connection) -> None:
    """Remove FK constraint from raw_events.trace_id.

    Events arrive before their parent trace is flushed via BatchSpanProcessor.
    A FK causes constraint failures. raw_events is an append-only log.
    """
    await conn.execute("PRAGMA foreign_keys = OFF")
    await conn.executescript("""
        CREATE TABLE raw_events_v1 (
            id TEXT PRIMARY KEY, trace_id TEXT NOT NULL, ...
        );
        INSERT OR IGNORE INTO raw_events_v1 SELECT * FROM raw_events;
        DROP TABLE raw_events;
        ALTER TABLE raw_events_v1 RENAME TO raw_events;
    """)
    await conn.execute("PRAGMA foreign_keys = ON")

MIGRATIONS: list[_Migration] = [_v0_initial_schema, _v1_drop_raw_events_fk]
```

The migration runner applies each migration exactly once, tracking the version in `schema_version`:

```python
async def _run_migrations(self) -> None:
    current = await self._get_schema_version()
    for i, migration in enumerate(MIGRATIONS):
        if i > current:
            await migration(self._conn)
            await self._set_schema_version(i)
            await self._conn.commit()
```

This is the same pattern used by Alembic, Flyway, and Liquibase — but hand-rolled in 50 lines without any external dependency.

---

## BatchSpanProcessor: Decoupling the Hot Path

The most important architectural decision in the tracing stack: **never block the hot path with storage I/O**.

When your code calls `span.end()` (which happens automatically when a `with tracer.start_span(...)` block exits), the span processor's `on_end()` is called synchronously. If `on_end()` does a database write, your user code waits for the write to complete. For an LLM agent making dozens of tool calls, this is unacceptable.

The `BatchSpanProcessor` solves this:

```python
class BatchSpanProcessor(SpanProcessor):
    def __init__(
        self,
        exporter: SpanProcessor,
        max_batch_size: int = 512,
        schedule_delay_ms: int = 5000,
    ) -> None:
        self._exporter = exporter
        self._queue: asyncio.Queue[Span] = asyncio.Queue()
        self._shutdown = False
        # Start background flush loop
        try:
            loop = asyncio.get_running_loop()
            self._flush_task = loop.create_task(self._flush_loop())
        except RuntimeError:
            pass  # No event loop yet; task starts on first on_end call

    def on_end(self, span: Span) -> None:
        # This runs synchronously in the hot path — must be instant
        self._queue.put_nowait(span)  # Never blocks; drops if full

    async def _flush_loop(self) -> None:
        while not self._shutdown:
            await asyncio.sleep(self._schedule_delay_s)
            await self._drain()

    async def _drain(self) -> None:
        batch: list[Span] = []
        while not self._queue.empty():
            batch.append(self._queue.get_nowait())
        for span in batch:
            self._exporter.on_end(span)
```

The hot path is: `put_nowait()` — adds the span to an in-memory queue. Zero I/O. The background `_flush_loop` wakes every 5 seconds (configurable) and drains the queue to storage.

If the queue reaches `max_batch_size` (512 by default), a drain is triggered immediately to prevent memory buildup.

---

## The Fire-and-Forget Trap (and How to Avoid It)

The `StorageExporter` (the actual database writer) faces a subtle problem. Its `on_end()` is called synchronously (from `BatchSpanProcessor._drain()`), but `SQLiteBackend.save_trace()` is async. It needs to schedule an async write without blocking.

The naive approach creates an asyncio task — a "fire and forget":

```python
def on_end(self, span: Span) -> None:
    loop = asyncio.get_running_loop()
    loop.create_task(self._backend.save_trace(trace))  # BUG: untracked
```

This works until shutdown. When `ReplayClient.__aexit__` calls `backend.close()`, there may be pending tasks that try to use the now-closed database connection:

```
ValueError: no active connection
```

The fix: track all pending tasks and await them in `shutdown()`:

```python
class StorageExporter(SpanProcessor):
    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._pending: list[asyncio.Task[None]] = []  # ← track tasks

    def on_end(self, span: Span) -> None:
        trace = Trace(id=span.trace_id, root_span_id=span.id, spans=[span])
        loop = asyncio.get_running_loop()
        task = loop.create_task(self._backend.save_trace(trace))
        self._pending.append(task)
        task.add_done_callback(self._pending.remove)  # ← auto-cleanup

    async def shutdown(self) -> None:
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
```

The `add_done_callback(self._pending.remove)` pattern is clean: when a task completes (success or failure), it removes itself from the tracking list. `shutdown()` awaits everything remaining.

---

## The FK Problem: Why `raw_events` Has No Foreign Key

During development, I discovered a subtle timing issue.

`PromptEvent` and `ToolCallEvent` are saved via `backend.save_event()` inside the span context — while the span is still running. The span itself is flushed to storage later, after the `BatchSpanProcessor`'s background task runs.

If `raw_events.trace_id` has a foreign key constraint to `traces.id`, saving an event before the trace is flushed causes:

```
StorageError: FOREIGN KEY constraint failed
```

The trace row doesn't exist yet. The event arrives before its parent.

The fix: drop the FK from `raw_events`. The table is conceptually an append-only event log — a time-series of AI operations. It is not a normalized relational table. Referential integrity is enforced at the application layer (events are only created within active traces), not the database layer.

This is the same design used in event sourcing patterns: the event store is append-first, queries reconstruct state from the log.

---

## From SQLite to ClickHouse: The Path Forward

For V2, the `StorageBackend` abstraction makes upgrading trivial:

```python
class ClickHouseBackend(StorageBackend):
    """High-throughput analytics backend for V2."""

    async def initialize(self) -> None:
        self._client = clickhouse_connect.get_client(...)
        # CREATE TABLE IF NOT EXISTS traces ... ENGINE = MergeTree()

    async def save_trace(self, trace: Trace) -> None:
        await self._client.insert("traces", [trace.model_dump(mode="json")])

    # ... implement the full interface
```

The entire SDK, CLI, and API server work unchanged. Only the storage implementation changes.

This is the Scuba pattern at Meta: start with a local store for development and small-scale production, graduate to a distributed columnar store when query volume justifies it. The interface stays stable; the engine swaps.

---

## Key Takeaways

- **SQLite WAL mode is production-ready for append-only trace workloads** — one writer, many readers, no blocking, zero infrastructure.
- **`BatchSpanProcessor` is essential:** the hot path must never wait for storage I/O. Queue spans in-memory; flush asynchronously in the background.
- **Track asyncio tasks explicitly** — fire-and-forget tasks cause `ValueError: no active connection` at shutdown. Use `self._pending` + `add_done_callback` + `asyncio.gather` in `shutdown()`.
- **Remove FKs from append-only log tables** — events that arrive before their parent trace is flushed will violate FK constraints. Enforce referential integrity at the application layer.
- **Abstract the storage backend from day one** — a 10-method ABC lets you swap SQLite for ClickHouse without touching a single line of SDK code.

---

**GitHub:** [AI Runtime Replay + Tracing SDK](https://github.com/ramesh152/ai-runtime-replay-tracing-sdk)

V2 adds a ClickHouse backend for analytics queries across millions of traces, plus a Grafana dashboard for real-time agent monitoring. Follow the repo for updates.

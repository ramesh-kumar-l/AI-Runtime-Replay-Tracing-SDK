# 5 Async Python Patterns I Learned Building a Production AI Tracing SDK

*Real production problems, concrete solutions, and the reasoning behind them — not toy async examples.*

---

Async Python looks deceptively simple. `async def`, `await`, done. Then you ship your first async service to production and discover: tasks that silently fail, database connections that close before writes finish, tests that pass locally and fail on CI, middleware that breaks the entire ASGI lifecycle.

Building the AI Runtime Replay + Tracing SDK — a production async Python system with asyncio, aiosqlite, FastAPI, and pytest-asyncio — taught me 5 patterns that I now apply in every async codebase I touch. None of them are in the official docs. All of them are in production code at major tech companies.

---

## Pattern 1: `ContextVar` for Span Propagation

### The Problem

Tracing needs to track the "current active span" so that nested function calls can automatically parent their spans under the right trace. In synchronous Python, you'd use a thread-local:

```python
import threading
_local = threading.local()
_local.current_span = span
```

Thread locals fail silently in asyncio. When you `await` something, the event loop may switch to a different coroutine running in the same thread. When your coroutine resumes, the thread local still has the value set by whoever ran last — which may not be you.

```python
# BUG: thread-local in async code
async def handler():
    _local.current_span = create_span("handler")
    await asyncio.sleep(0)     # ← yields; another coroutine runs
    span = _local.current_span # ← may be another coroutine's span!
```

### The Solution

`contextvars.ContextVar` is the async-safe equivalent of a thread local. Each `asyncio.Task` inherits a copy of the context from its parent and gets its own independent copy thereafter.

```python
from contextvars import ContextVar
from replay.tracing.span import LiveSpan

_current_span: ContextVar[LiveSpan | None] = ContextVar(
    "current_span", default=None
)

def get_current_span() -> LiveSpan | None:
    return _current_span.get()

def set_current_span(span: LiveSpan | None) -> None:
    _current_span.set(span)
```

The span context manager sets and restores the `ContextVar`:

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def start_span_async(name: str):
    span = LiveSpan(name=name)
    token = _current_span.set(span)  # save old value; set new
    try:
        yield span
        span.end()
    except Exception as exc:
        span.record_exception(exc)
        raise
    finally:
        _current_span.reset(token)  # restore previous value
```

The `token` returned by `.set()` remembers the previous value. `.reset(token)` restores it exactly. This is the correct way to use `ContextVar` in a nested context — it handles the case where spans nest inside each other (`@trace` inside another `@trace`).

**Context propagation into new tasks:** When you `asyncio.create_task()`, the new task inherits the current context snapshot. This means the spawned task sees the same current span:

```python
async with tracer.start_span_async("parent") as parent_span:
    # child_task inherits context — it sees parent_span as current
    child_task = asyncio.create_task(child_work())
```

This is how distributed tracing works correctly across `asyncio.gather()` and `asyncio.create_task()` without any explicit span passing.

---

## Pattern 2: Task Tracking to Prevent Fire-and-Forget Leaks

### The Problem

When synchronous code (like a `SpanProcessor.on_end()` call) needs to kick off async work, the natural instinct is:

```python
def on_end(self, span: Span) -> None:
    loop = asyncio.get_running_loop()
    loop.create_task(self._backend.save_trace(trace))  # BUG
```

This creates a task that runs in the background — "fire and forget." The problem surfaces at shutdown:

1. `ReplayClient.__aexit__` is called
2. `backend.close()` closes the SQLite connection
3. The pending write task wakes up, tries to use the closed connection
4. `ValueError: no active connection`

Even worse, if the task raises an exception, it's swallowed silently unless you have a global `loop.set_exception_handler()` configured.

### The Solution

Track all pending tasks and drain them in `shutdown()`:

```python
class StorageExporter(SpanProcessor):
    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._pending: list[asyncio.Task[None]] = []

    def on_end(self, span: Span) -> None:
        trace = Trace(id=span.trace_id, root_span_id=span.id, spans=[span])
        loop = asyncio.get_running_loop()
        task = loop.create_task(self._backend.save_trace(trace))
        self._pending.append(task)
        task.add_done_callback(self._pending.remove)  # auto-cleanup on done

    async def shutdown(self) -> None:
        if self._pending:
            # Await all; return_exceptions=True prevents one failure
            # from cancelling the others
            await asyncio.gather(*list(self._pending), return_exceptions=True)
```

The `add_done_callback(self._pending.remove)` is the key insight: when a task completes (success or exception), it automatically removes itself from the tracking list. `shutdown()` awaits everything still pending.

`return_exceptions=True` in `asyncio.gather()` means a single task failure doesn't cancel all others. You capture all errors and can log them; writes that succeeded still complete.

**When `# noqa: RUF006` is appropriate:** ruff's RUF006 rule flags `create_task()` calls without task tracking. If you genuinely intend fire-and-forget (for example, a background health-check ping where a failure doesn't matter), suppress with `# noqa: RUF006` and add a comment explaining why.

---

## Pattern 3: aiosqlite Connection Lifecycle

### The Problem

Every async database library has a footgun around connection management. `aiosqlite` is no exception.

The naive pattern — creating a new connection per query — is correct in some ORMs but wrong for raw `aiosqlite`:

```python
# BUG: new connection per query
async def save_trace(self, trace: Trace) -> None:
    async with aiosqlite.connect(self._db_path) as conn:
        await conn.execute("INSERT INTO traces ...")
        await conn.commit()
```

This is slow (connection open/close has overhead) and loses your PRAGMA settings. WAL mode set on one connection is not visible to a new connection until it's set on that connection too.

### The Solution

One connection per backend instance, opened in `initialize()` and closed in `close()`:

```python
class SQLiteBackend(StorageBackend):
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        # Set PRAGMAs once on the connection; they persist for its lifetime
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA synchronous=NORMAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.row_factory = aiosqlite.Row
        await self._run_migrations()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def save_trace(self, trace: Trace) -> None:
        assert self._conn, "Backend not initialized"
        await self._conn.execute(
            "INSERT OR REPLACE INTO traces (id, ...) VALUES (?, ...)",
            (trace.id, ...)
        )
        await self._conn.commit()
```

**WAL mode note:** `PRAGMA journal_mode=WAL` affects the database file, not just the connection. Setting it once makes it persist across connections — but only after the first connection sets it. If your database file is new, the first `initialize()` call sets WAL mode permanently.

**In-memory SQLite for tests:** Use `SQLiteBackend(":memory:")`. In-memory databases are connection-scoped — each connection is a separate database. This means tests are perfectly isolated: each fixture gets a fresh, empty database. Speed is also orders of magnitude faster than disk-based SQLite.

---

## Pattern 4: ASGI Middleware for Trace Injection

### The Problem

Adding HTTP request tracing to a FastAPI app sounds easy: add middleware, wrap each request in a span. But ASGI middleware has a specific interface that's easy to get wrong.

The naive approach — subclassing `BaseHTTPMiddleware` from Starlette — has a known issue: it buffers the response body in memory, breaking streaming responses and server-sent events.

### The Solution

Implement the raw ASGI callable interface directly:

```python
from collections.abc import Awaitable, Callable
from typing import Any

_ASGIScope = dict[str, Any]
_ASGIReceive = Callable[[], Awaitable[dict[str, Any]]]
_ASGISend = Callable[[dict[str, Any]], Awaitable[None]]

class TraceMiddleware:
    def __init__(self, app: ...) -> None:
        self._app = app

    async def __call__(
        self,
        scope: _ASGIScope,
        receive: _ASGIReceive,
        send: _ASGISend,
    ) -> None:
        # CRITICAL: only handle HTTP; pass lifespan and websocket through
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        method = scope.get("method", "GET")
        path = scope.get("path", "/")

        async with tracer.start_span_async(
            f"{method} {path}",
            kind=SpanKind.SERVER,
        ) as span:
            status_code = 200

            async def send_with_capture(message: dict[str, Any]) -> None:
                nonlocal status_code
                if message["type"] == "http.response.start":
                    status_code = message.get("status", 200)
                await send(message)  # ← pass through immediately, no buffering

            await self._app(scope, receive, send_with_capture)
            span.set_attribute("http.status_code", status_code)
```

**Key points:**

1. **`scope["type"] != "http"` guard:** ASGI receives three types of scopes: `"lifespan"`, `"http"`, and `"websocket"`. Your middleware must pass non-HTTP scopes through unchanged. Forgetting this guard means you intercept the lifespan startup event, break the app's startup sequence, and get `AttributeError: 'State' object has no attribute 'storage'`.

2. **Non-buffering `send` wrapper:** The `send_with_capture` function wraps `send` only to read the status code from `http.response.start`. It calls `await send(message)` immediately — no buffering. Streaming responses work correctly.

3. **W3C traceparent extraction:** For distributed tracing, extract the parent context from incoming headers:

```python
headers = dict(scope.get("headers", []))
carrier = {k.decode(): v.decode() for k, v in headers.items()}
remote_ctx = extract(carrier)  # parses "traceparent: 00-<trace_id>-<span_id>-01"
```

---

## Pattern 5: pytest-asyncio Without Footguns

### The Problem

`pytest-asyncio` has several sharp edges that cause confusing failures:

1. **conftest collisions** — multiple `conftest.py` files across packages all import as `tests.conftest`
2. **`httpx.ASGITransport` skips lifespan** — app state initialized in `@app.lifespan` is never set
3. **`asyncio_mode` must be explicit** — default mode requires `@pytest.mark.asyncio` on every test

### Solution 1: Remove `__init__.py` from test dirs + `--import-mode=importlib`

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
addopts = "--tb=short -q --import-mode=importlib"
```

With `__init__.py` in test directories, pytest resolves each `conftest.py` as `tests.conftest`. In a monorepo with 10 packages, 10 different files claim the same module name and pytest crashes:

```
ValueError: Plugin already registered: conftest=tests.conftest
```

Without `__init__.py`, pytest uses the file path as the unique identity in `importlib` mode. Each conftest becomes `packages.core.tests.conftest`, `packages.storage.tests.conftest`, etc. — unique, no collision.

### Solution 2: Manual Storage Initialization in API Tests

```python
# WRONG: relies on lifespan
@pytest_asyncio.fixture
async def api_client(app):
    async with AsyncClient(transport=ASGITransport(app=app), ...) as client:
        yield client  # BUG: app.state.storage was never set

# CORRECT: initialize storage manually
@pytest_asyncio.fixture
async def api_client(tmp_path):
    cfg = ServerConfig(db_path=str(tmp_path / "test.db"))
    application = create_app(cfg)
    storage = SQLiteBackend(cfg.db_path)
    await storage.initialize()
    application.state.storage = storage
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://test",
    ) as client:
        yield client
    await storage.close()
```

`httpx.ASGITransport` sends only `"http"` scope messages — it never sends `"lifespan"` scope. The `@app.on_event("startup")` / `@app.lifespan` handler that initializes `app.state.storage` never fires. You must set `app.state.storage` manually in the fixture.

### Solution 3: In-Memory SQLite for All Storage Tests

```python
@pytest_asyncio.fixture
async def backend():
    async with SQLiteBackend(":memory:") as b:
        yield b

# Faster than tmp_path, perfectly isolated, no cleanup needed
```

In-memory SQLite databases are scoped to their connection. Each test fixture gets a fresh empty database. No file cleanup, no cross-test pollution, and ~10x faster than disk-based SQLite.

---

## Bonus: `typing.Self` for Async Context Managers

When you define an async context manager on a base class:

```python
class StorageBackend(ABC):
    async def __aenter__(self) -> "StorageBackend":  # BUG
        await self.initialize()
        return self
```

Then use it with a subclass:

```python
async with SQLiteBackend("replay.db") as backend:
    backend.execute(...)  # type: SQLiteBackend? or StorageBackend?
```

mypy infers `backend` as `StorageBackend`, not `SQLiteBackend`. You lose access to any `SQLiteBackend`-specific methods.

The fix: use `typing.Self`, available in Python 3.11+:

```python
from typing import Self

class StorageBackend(ABC):
    async def __aenter__(self) -> Self:  # ← Self = "whatever subclass I am"
        await self.initialize()
        return self
```

Now `async with SQLiteBackend(...) as backend:` gives mypy a `SQLiteBackend`. `async with PostgresBackend(...) as backend:` gives a `PostgresBackend`. Correct in every case without any per-class override.

---

## Key Takeaways

- **Use `ContextVar` for any per-task state in asyncio** — thread locals break under `await`. `ContextVar` is scoped to each task's context and propagates to `create_task()` children.
- **Track every `create_task()` call** — untracked tasks cause `ValueError` at shutdown. `self._pending` + `add_done_callback(list.remove)` + `asyncio.gather` in `shutdown()` is the correct pattern.
- **One aiosqlite connection per backend, PRAGMAs set once** — creating a connection per query is slow and loses WAL mode settings.
- **ASGI middleware must check `scope["type"] != "http"` first** — failing to pass lifespan and websocket scopes through breaks the entire ASGI lifecycle.
- **`httpx.ASGITransport` skips lifespan** — initialize app state explicitly in test fixtures; don't rely on startup handlers.

---

**GitHub:** [AI Runtime Replay + Tracing SDK](https://github.com/ramesh152/ai-runtime-replay-tracing-sdk)

These patterns hold across any production async Python codebase — not just tracing. V2 will add a `PostgresBackend` that demonstrates the same connection lifecycle patterns at the connection pool level. Follow the repo for updates.

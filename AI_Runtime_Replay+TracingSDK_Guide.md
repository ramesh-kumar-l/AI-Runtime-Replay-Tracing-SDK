# AI Runtime Replay + Tracing SDK — Complete Engineer's Guide

> Everything a new engineer needs to understand, run, and extend this platform.  
> No source-code archaeology required.

---

## Table of Contents

1. [What Is This?](#1-what-is-this)
2. [Prerequisites](#2-prerequisites)
3. [Quick Start — 5 Minutes to First Trace](#3-quick-start)
4. [Project Architecture](#4-project-architecture)
5. [Core Concepts](#5-core-concepts)
6. [SDK Reference](#6-sdk-reference)
7. [Storage API Reference](#7-storage-api-reference)
8. [Replay Engine Reference](#8-replay-engine-reference)
9. [CLI Reference](#9-cli-reference)
10. [API Server Reference](#10-api-server-reference)
11. [Configuration Reference](#11-configuration-reference)
12. [Testing Guide](#12-testing-guide)
13. [Security: PII Masking and Secret Redaction](#13-security)
14. [OpenTelemetry Integration](#14-opentelemetry-integration)
15. [Roadmap](#15-roadmap)
16. [Contributing](#16-contributing)
17. [Troubleshooting FAQ](#17-troubleshooting-faq)

---

## 1. What Is This?

The **AI Runtime Replay + Tracing SDK** is a production-grade observability platform for AI/LLM systems built in Python. It does three things:

| Capability | What it means |
|---|---|
| **Tracing** | Capture every function call, LLM prompt, and tool invocation as structured spans |
| **Storage** | Persist traces locally to SQLite (zero infrastructure required) |
| **Replay** | Re-execute any recorded trace deterministically and compare the output to the original |

**The key insight:** LLMs are non-deterministic and expensive to re-run. This SDK lets you record a trace once, then replay it offline — frozen in time, with the original inputs — to debug failures, test changes, and verify behavior without calling the API again.

**Who is it for?**
- Engineers building LLM agents who need to debug production failures
- Teams adding observability to AI workflows without a Datadog/Honeycomb budget
- Platform engineers who want a swappable, typed storage backend for traces

---

## 2. Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | Uses `StrEnum`, `Self`, `tomllib` |
| uv | latest | `pip install uv` or `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Git | any | For cloning |

No Docker, no external databases, no API keys required for basic usage.

---

## 3. Quick Start

### Install

```bash
git clone https://github.com/ramesh152/ai-runtime-replay-tracing-sdk
cd ai-runtime-replay-tracing-sdk

# Install all workspace packages into a shared virtual environment
uv sync
```

### Your First Trace (< 5 minutes)

```python
# quick_start.py
import asyncio
from replay.sdk import ReplayClient, trace, trace_async

async def main():
    # 1. Initialize the client (sets the global singleton)
    async with ReplayClient.configure(service_name="demo") as client:

        # 2. Decorate any function — it's now automatically traced
        @trace
        def compute(n: int) -> int:
            return n ** 2

        # 3. Use a manual span for more control
        async with client.tracer.start_span_async("demo-root") as root:
            result = compute(7)
            root.set_attribute("result", result)

        # 4. Force-flush spans to storage
        await client.tracer.force_flush()

        # 5. List what was recorded
        traces = await client.backend.list_traces(limit=5)
        for t in traces:
            print(f"trace_id={t.id}  spans={len(t.spans)}  duration={t.duration_ms:.1f}ms")

asyncio.run(main())
```

```bash
uv run python quick_start.py
# trace_id=3f8a1b2c...  spans=2  duration=0.4ms
```

### Try the CLI

```bash
# List recorded traces
uv run replay trace list

# Inspect a specific trace (copy a trace_id from above)
uv run replay trace inspect 3f8a1b2c...

# Replay a trace deterministically
uv run replay replay run 3f8a1b2c...

# Get help for any command
uv run replay --help
```

### Run All Tests

```bash
uv run pytest packages/ apps/ tests/ -v
# 109 passed in ~4s
```

---

## 4. Project Architecture

### 4.1 Monorepo Layout

```
ai-runtime-replay-tracing-sdk/
├── packages/                   # 10 independent Python packages
│   ├── core/                   # replay.core — types, schemas, exceptions
│   ├── storage/                # replay.storage — SQLite backend
│   ├── tracing/                # replay.tracing — tracer + processors
│   ├── sdk/                    # replay.sdk — user-facing API
│   ├── replay-engine/          # replay.replay_engine — deterministic replay
│   ├── cli/                    # replay.cli — CLI commands (Typer)
│   ├── otel/                   # replay.otel — OpenTelemetry bridge
│   ├── security/               # replay.security — PII masking
│   ├── testing/                # replay.testing — test utilities
│   └── memory-bank/            # replay.memory_bank — memory-bank CLI
├── apps/
│   └── api-server/             # FastAPI HTTP server
├── tests/
│   └── integration/            # Cross-package end-to-end tests
├── examples/                   # Ready-to-run usage examples
├── benchmarks/                 # Performance benchmarks
├── memory-bank/                # Architecture docs and decisions
├── .github/workflows/          # CI: lint + typecheck + test
├── pyproject.toml              # Root workspace config
└── CLAUDE.md                   # Quick orientation for AI assistants
```

Each package lives in `packages/<name>/src/replay/<subpackage>/` and is a member of the uv workspace. All packages share the `replay.*` namespace (PEP 420 implicit namespace packages).

### 4.2 Package Dependency Graph

```
stdlib + pydantic
        │
    replay.core                ← Zero heavy deps; pure types
    ┌───┴────────┐
replay.storage  replay.security (optional)
    └───┬────────┘
  replay.tracing
        │
  replay.replay_engine
        │
    replay.sdk ──── replay.otel (optional)
        │
    replay.cli ──── replay.memory_bank
        │
  apps/api-server
```

**Rule:** Dependencies only flow downward. No circular imports.

### 4.3 Data Flow: User Code → Storage → Replay

```
User code
  │
  ▼
@trace decorator / tracer.start_span()
  │  creates LiveSpan (mutable)
  ▼
span.end() called (exit context manager)
  │  converts LiveSpan → Span (immutable, Pydantic frozen=True)
  ▼
SpanProcessor pipeline (in registration order):
  ├── SecuritySpanProcessor → redacts PII and secrets from attributes
  └── BatchSpanProcessor   → queues span, schedules async flush
                                  │
                                  ▼ (background, non-blocking)
                          StorageExporter.on_end()
                                  │
                                  ▼
                          SQLiteBackend.save_trace()
                                  │
                                  ▼
                          SQLite (WAL mode, concurrent readers)
```

**Replay path:**

```
ReplayEngine.replay(trace_id)
  │
  ├── Load original Trace from SQLiteBackend
  ├── Build ReplayTimeline (ordered spans by start_time)
  ├── Build DeterministicContext (FrozenClock from original timestamps)
  ├── Run ReplayExecutor step-by-step (max_steps limit)
  ├── Reconstruct replayed Trace from executed spans
  └── ReplayDiffer.diff(original, replayed) → list[SpanDiff]
        │
        ▼
  ReplayResult (deterministic, diffs, checkpoints, duration_ms)
```

---

## 5. Core Concepts

### 5.1 Spans and Traces

A **Span** is a single unit of work. It has:
- A name (`"llm.gpt-4"`, `"web_search"`, `"GET /api/data"`)
- A start time and end time (UTC, timezone-aware)
- A status: `UNSET`, `OK`, or `ERROR`
- A dict of attributes (key-value metadata)
- A list of timestamped events

A **Trace** is a tree of spans sharing the same `trace_id`. One span is the root; others may have a `parent_span_id` pointing to another span in the trace.

```
trace_id: abc123
├── root span: "process-request" (0ms → 150ms)
│   ├── child span: "llm.gpt-4" (10ms → 130ms)
│   └── child span: "save-result" (135ms → 145ms)
```

**ID formats:**
- `trace_id`: 32-character hex string (UUID4 without hyphens)
- `span_id`: 16-character hex string

### 5.2 Events

Events are structured records attached to a trace but stored separately. They capture the payload of AI-specific operations.

| Event Type | Captures |
|---|---|
| `PromptEvent` | model, prompt, response, token usage, latency, finish reason |
| `ToolCallEvent` | tool name, input dict, output, success flag, duration |
| `MemoryEvent` | memory key, operation (read/write/delete), value summary |

Events are linked to their parent trace and span by `trace_id` and `span_id`. They live in the `raw_events` table, which has no foreign key constraint (events may be saved before the parent span is flushed).

### 5.3 The SpanProcessor Pipeline

When a span ends, it passes through a chain of `SpanProcessor` objects in order. Each processor sees the completed `Span` and can transform, forward, or drop it.

**Built-in processors:**

| Processor | Role |
|---|---|
| `SecuritySpanProcessor` | Redacts secrets and PII from span attributes (optional) |
| `BatchSpanProcessor` | Queues spans and flushes them asynchronously to avoid blocking user code |
| `StorageExporter` | Writes each span to the `StorageBackend` as an asyncio task |
| `ConsoleExporter` | Prints span JSON to stdout (development only) |

**Default pipeline (when using `ReplayClient`):**

```
SecuritySpanProcessor (if added)
    ↓
BatchSpanProcessor (wraps StorageExporter)
    ↓
StorageExporter → SQLiteBackend
```

You can add a custom processor by subclassing `SpanProcessor` and adding it via `Tracer(processors=[...])`.

### 5.4 Deterministic Replay

Replay works by re-executing the spans from a recorded trace with all sources of non-determinism removed:

- **FrozenClock** — returns the original span timestamps in order instead of wall-clock time
- **Seeded RNG** — `rng_seed` in `ReplayConfig` makes any randomness reproducible
- **CallInterceptor** — in `mock_external_calls=True` mode, returns recorded outputs instead of making live calls

After replay, the `ReplayDiffer` compares the original and replayed traces span-by-span, field-by-field. Any structural difference is a `SpanDiff`.

```
deterministic=True  → replayed trace is structurally identical to original
deterministic=False → diffs describe exactly what changed
```

---

## 6. SDK Reference

### 6.1 ReplayClient

The primary entry point. Initialize once at startup; use everywhere.

```python
from replay.sdk import ReplayClient

# Option A: Global singleton (recommended)
async with ReplayClient.configure(
    service_name="my-service",        # tag on all traces
    storage_url="sqlite:///replay.db", # where to store traces
    console_export=False,              # print spans to stdout?
) as client:
    ...  # client is active here; shuts down on exit

# Option B: Manual lifecycle
from replay.sdk.config import ReplayConfig
config = ReplayConfig(service_name="my-service")
client = ReplayClient(config)
await client.initialize()
# ... do work ...
await client.shutdown()

# Access the global client anywhere
from replay.sdk import get_client
client = get_client()  # returns None if not configured
```

**Properties:**
- `client.tracer` → the `Tracer` instance (raises if not initialized)
- `client.backend` → the `SQLiteBackend` instance (raises if not initialized)
- `client.config` → the `ReplayConfig` object

### 6.2 `@trace` and `@trace_async` Decorators

Automatically wrap any function in a span.

```python
from replay.sdk import trace, trace_async

# Sync function — zero config
@trace
def process_data(items: list[str]) -> int:
    return len(items)

# Sync with custom name and static attributes
@trace(name="data.process", attributes={"version": "2"})
def process_v2(items: list[str]) -> int:
    return len(items)

# Async function
@trace_async
async def fetch_data(url: str) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            return await resp.json()
```

**Behavior:**
- Span name defaults to `function.__qualname__`
- Sets `SpanStatus.OK` on success
- Calls `span.record_exception(exc)` and re-raises on exception
- Is a no-op if `ReplayClient` is not initialized or `enabled=False`

### 6.3 `trace_prompt()` — LLM Call Tracing

Async context manager for recording LLM prompt/response pairs.

```python
from replay.sdk.llm import trace_prompt

async with trace_prompt(
    model="gpt-4o",
    prompt=user_message,
    provider="openai",            # optional, default "unknown"
    system_prompt=system_message, # optional
    client=client,                # optional, uses global if omitted
) as ctx:
    response = await openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": user_message}],
    )
    # Populate ctx with the response data
    ctx["response"] = response.choices[0].message.content
    ctx["token_usage"] = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "total_tokens": response.usage.total_tokens,
    }
    ctx["finish_reason"] = response.choices[0].finish_reason
```

**What it records:**
- A `CLIENT` span named `llm.<model>`
- Attributes: `llm.model`, `llm.provider`, `llm.prompt_length`, `llm.total_tokens`, `llm.latency_ms`
- A `PromptEvent` saved to `raw_events` with the full prompt and response

**`ctx` keys read by the framework:**

| Key | Type | Purpose |
|---|---|---|
| `response` | `str` | LLM output text |
| `token_usage` | `dict` | `{prompt_tokens, completion_tokens, total_tokens}` |
| `finish_reason` | `str` | `"stop"`, `"length"`, etc. |

### 6.4 `trace_tool()` — Function/Tool Tracing

Async context manager for recording tool or function calls.

```python
from replay.sdk.tools import trace_tool

async with trace_tool(
    tool_name="web_search",
    tool_input={"query": "Python async patterns"},
    client=client,   # optional
) as ctx:
    results = await search_engine.search(query)
    ctx["output"] = results[:3]   # truncate for storage
```

**What it records:**
- An `INTERNAL` span named `tool.<tool_name>`
- A `ToolCallEvent` with `tool_name`, `tool_input`, `tool_output`, `success`, `duration_ms`

### 6.5 Manual Span API

For fine-grained control, use the `Tracer` directly.

```python
from replay.core.enums import SpanKind

tracer = client.tracer

# Synchronous span (with-statement)
with tracer.start_span(
    "operation-name",
    kind=SpanKind.INTERNAL,          # INTERNAL | CLIENT | SERVER | PRODUCER | CONSUMER
    attributes={"key": "value"},
) as span:
    span.set_attribute("dynamic_key", 42)
    span.add_event("checkpoint", {"progress": 0.5})
    result = do_work()
    span.set_status(SpanStatus.OK)

# Async span (async with-statement)
async with tracer.start_span_async("async-op") as span:
    await asyncio.sleep(0.1)
    span.set_attribute("complete", True)

# Force-flush all buffered spans to storage
await tracer.force_flush()

# Graceful shutdown (flushes + closes)
await tracer.shutdown()
```

**`LiveSpan` methods:**

| Method | Signature | Description |
|---|---|---|
| `set_attribute` | `(key: str, value: Any) → None` | Add/overwrite an attribute |
| `add_event` | `(name: str, attributes: dict) → None` | Timestamped annotation |
| `set_status` | `(status: SpanStatus, message: str = "") → None` | Set outcome |
| `record_exception` | `(exc: Exception) → None` | Log exception + set ERROR status |

### 6.6 Context Helpers

Access and mutate the currently active span from anywhere in the call stack.

```python
from replay.sdk.context import (
    current_span,
    current_trace_id,
    current_span_id,
    add_span_attribute,
    add_span_event,
)

def deep_function():
    # Works even if called from within a @trace-decorated function
    add_span_attribute("user_id", 42)
    add_span_event("db_query_start", {"table": "users"})
    trace_id = current_trace_id()   # str | None
    span = current_span()           # LiveSpan | None
```

These use `contextvars.ContextVar` under the hood — they are safe across `asyncio.Task` boundaries.

### 6.7 ASGI Middleware

Add one line to any FastAPI or Starlette app for automatic HTTP request tracing.

```python
from fastapi import FastAPI
from replay.sdk.middleware import TraceMiddleware

app = FastAPI()
app.add_middleware(TraceMiddleware)

@app.get("/compute/{n}")
async def compute(n: int):
    add_span_attribute("input", n)
    return {"result": n ** 2}
```

**What it captures per request:**
- Span name: `"{METHOD} {path}"` (e.g., `"GET /compute/7"`)
- Attributes: `http.method`, `http.path`, `http.scheme`, `http.status_code`
- W3C `traceparent` header extraction for distributed tracing
- `SpanStatus.ERROR` for HTTP 4xx/5xx responses

---

## 7. Storage API Reference

### 7.1 `SQLiteBackend`

```python
from replay.storage.sqlite import SQLiteBackend

# Open as context manager (recommended — handles initialize + close)
async with SQLiteBackend("replay.db") as backend:
    # Write
    await backend.save_trace(trace)
    await backend.save_event(prompt_event)

    # Read
    trace = await backend.get_trace(trace_id)        # Trace | None
    events = await backend.get_events(trace_id)      # list[BaseEvent]
    events = await backend.get_events(trace_id, span_id="abc123")

    # Query
    traces = await backend.list_traces(
        limit=50,
        offset=0,
        service_name="my-service",   # filter by service tag
    )
    count = await backend.count_traces()  # int

    # Delete
    deleted = await backend.delete_trace(trace_id)  # bool

# Manual lifecycle (if you need to share across contexts)
backend = SQLiteBackend("replay.db")
await backend.initialize()
# ... use backend ...
await backend.close()
```

**In-memory SQLite (for tests):**
```python
async with SQLiteBackend(":memory:") as backend:
    ...
```

### 7.2 Database Schema

The database has four tables:

```sql
-- One row per trace
CREATE TABLE traces (
    id             TEXT PRIMARY KEY,
    root_span_id   TEXT NOT NULL,
    metadata       TEXT NOT NULL,  -- JSON: service_name, tags, etc.
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT '1.0'
);

-- One row per span
CREATE TABLE spans (
    id             TEXT PRIMARY KEY,
    trace_id       TEXT NOT NULL REFERENCES traces(id),
    parent_span_id TEXT,
    name           TEXT NOT NULL,
    kind           TEXT NOT NULL,
    start_time     TEXT NOT NULL,
    end_time       TEXT,
    status         TEXT NOT NULL DEFAULT 'UNSET',
    status_message TEXT,
    attributes     TEXT NOT NULL DEFAULT '{}',  -- JSON
    events         TEXT NOT NULL DEFAULT '[]'   -- JSON
);

-- Append-only event log (no FK to traces — events may arrive early)
CREATE TABLE raw_events (
    id         TEXT PRIMARY KEY,
    trace_id   TEXT NOT NULL,
    span_id    TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload    TEXT NOT NULL,   -- JSON
    timestamp  TEXT NOT NULL
);

-- Migration cursor
CREATE TABLE schema_version (
    version    INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
```

**Why no FK on `raw_events.trace_id`?** Events (e.g., `PromptEvent`) are saved inside the span context, before the span is flushed via `BatchSpanProcessor`. Adding a foreign key would cause constraint failures because the `traces` row doesn't exist yet. The table is treated as an append-first log.

---

## 8. Replay Engine Reference

### 8.1 `ReplayEngine.replay()`

```python
from replay.replay_engine import ReplayEngine
from replay.core.replay_models import ReplayConfig
from replay.core.enums import ReplayMode

engine = ReplayEngine(backend)

result = await engine.replay(
    trace_id,                    # str: the trace to replay
    config=ReplayConfig(
        mode=ReplayMode.FULL,    # FULL | PARTIAL | STEP | MOCK
        max_steps=100,           # stop after N spans (None = unlimited)
        freeze_time=True,        # use original timestamps (not wall clock)
        capture_checkpoints=True,# snapshot state after each step
        rng_seed=42,             # seed any RNG for reproducibility
        mock_external_calls=False,# return recorded outputs instead of live calls
    )
)
```

### 8.2 `ReplayResult` Fields

| Field | Type | Description |
|---|---|---|
| `succeeded` | `bool` | (property) `error is None` and `replayed_trace is not None` |
| `deterministic` | `bool` | `True` if replayed trace has zero diffs from original |
| `diffs` | `list[SpanDiff]` | All detected differences |
| `steps_executed` | `int` | Number of spans replayed |
| `duration_ms` | `float \| None` | (property) Wall-clock time of replay |
| `error` | `str \| None` | Error message if replay failed |
| `checkpoints` | `list[ReplayCheckpoint]` | Execution snapshots (if enabled) |
| `original_trace` | `Trace` | The source trace from storage |
| `replayed_trace` | `Trace \| None` | The reconstructed trace |
| `config` | `ReplayConfig` | Config used for this replay |

**Note:** `succeeded` and `duration_ms` are `@property` methods, not Pydantic fields. They do not appear in `result.model_dump()`.

### 8.3 `ReplayConfig` Options

| Field | Type | Default | Description |
|---|---|---|---|
| `mode` | `ReplayMode` | `FULL` | Replay strategy |
| `max_steps` | `int \| None` | `None` | Stop after N spans |
| `freeze_time` | `bool` | `True` | Use original timestamps |
| `capture_checkpoints` | `bool` | `False` | Snapshot after each step |
| `rng_seed` | `int \| None` | `None` | Seed for reproducible RNG |
| `mock_external_calls` | `bool` | `False` | Return recorded outputs |

### 8.4 `SpanDiff` Fields

| Field | Type | Description |
|---|---|---|
| `kind` | `DiffKind` | `ADDED`, `REMOVED`, or `MODIFIED` |
| `span_id` | `str` | The span that differs |
| `span_name` | `str \| None` | Human-readable span name |
| `field` | `str \| None` | Which field changed (`"status"`, `"attributes.user_id"`) |
| `original_value` | `Any` | Value in the original trace |
| `replayed_value` | `Any` | Value in the replayed trace |

---

## 9. CLI Reference

All commands are run via `uv run replay <command>`.

### 9.1 `replay trace`

**List traces:**
```bash
uv run replay trace list [OPTIONS]

Options:
  --limit N       Max traces to return (default: 20)
  --offset N      Pagination offset (default: 0)
  --service NAME  Filter by service name
  --json          Output as JSON instead of Rich table
  --db PATH       Path to SQLite database (default: replay.db)
```

Example output:
```
┌──────────────────────────────────┬───────────┬────────┬──────────────┐
│ Trace ID                         │ Service   │ Spans  │ Duration     │
├──────────────────────────────────┼───────────┼────────┼──────────────┤
│ 3f8a1b2c4d5e6f7a8b9c0d1e2f3a4b5c │ demo      │ 2      │ 0.4ms        │
│ 7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d │ my-service│ 5      │ 132.7ms      │
└──────────────────────────────────┴───────────┴────────┴──────────────┘
```

**Inspect a trace:**
```bash
uv run replay trace inspect <TRACE_ID> [--db PATH]
```

Example output:
```
Trace: 3f8a1b2c4d5e6f7a8b9c0d1e2f3a4b5c
Service: demo  |  Spans: 2  |  Duration: 0.4ms

Spans:
  [OK] demo-root         0.0ms → 0.4ms
    [OK] compute           0.1ms → 0.2ms  (attributes: result=49)
```

### 9.2 `replay replay`

**Run a replay:**
```bash
uv run replay replay run <TRACE_ID> [OPTIONS]

Options:
  --steps N     Max steps to replay
  --mock        Enable mock mode (return recorded outputs)
  --checkpoints Capture state snapshots
  --db PATH     Path to SQLite database
```

Example output:
```
Replaying trace 3f8a1b2c...
Steps executed: 2
Deterministic: YES
Duration: 1.2ms
```

**Diff two traces:**
```bash
uv run replay replay diff <TRACE_ID_1> <TRACE_ID_2> [--json] [--db PATH]
```

**Show replay timeline:**
```bash
uv run replay replay timeline <TRACE_ID> [--db PATH]
```

### 9.3 `replay memory`

**Initialize memory bank:**
```bash
uv run replay memory init [--path memory-bank]
# Creates memory-bank/ with 25+ architecture and decision docs
```

**Run diagnostics:**
```bash
uv run replay memory doctor [--path memory-bank]
# Checks for missing files, outdated sections, broken links
```

**Sync memory bank** (scaffold):
```bash
uv run replay memory sync [--path memory-bank]
```

---

## 10. API Server Reference

### 10.1 Running the Server

```bash
# Development (auto-reload)
uv run uvicorn api_server.main:app --reload --host 0.0.0.0 --port 8000

# With custom database
REPLAY_STORAGE_URL=sqlite:///my_traces.db uv run uvicorn api_server.main:app
```

### 10.2 Endpoints

#### Health

```
GET /health
→ 200 {"status": "healthy"}
→ 503 {"status": "unhealthy", "error": "..."} (if storage is down)
```

#### Traces

```
GET /traces?limit=20&offset=0&service_name=my-service
→ 200 [{"id": "...", "root_span_id": "...", "spans": [...], ...}, ...]

GET /traces/{trace_id}
→ 200 {"id": "...", "spans": [...], "metadata": {...}}
→ 404 {"detail": "Trace not found"}

POST /traces
Body: {"id": "...", "root_span_id": "...", "spans": [...]}
→ 201 {"id": "...", "message": "Trace created"}
→ 400 {"detail": "Validation error"}

DELETE /traces/{trace_id}
→ 200 {"id": "...", "deleted": true}
→ 404 {"detail": "Trace not found"}
```

#### Spans

```
GET /spans/{trace_id}
→ 200 [{"id": "...", "name": "...", "status": "OK", ...}, ...]

GET /spans/{trace_id}/{span_id}
→ 200 {"id": "...", "name": "...", "attributes": {...}}
→ 404 {"detail": "Span not found"}
```

#### Replay

```
POST /replay/{trace_id}
Body (optional): {"mode": "FULL", "freeze_time": true, "capture_checkpoints": false}
→ 200 {
    "deterministic": true,
    "steps_executed": 5,
    "diffs": [],
    "error": null,
    "duration_ms": 2.3
  }
→ 404 {"detail": "Trace not found"}
→ 500 {"detail": "Replay failed: ..."}
```

### 10.3 Docker

```bash
# Build
docker build -t replay-api apps/api-server/

# Run
docker run -p 8000:8000 -e REPLAY_STORAGE_URL=sqlite:///data/replay.db \
  -v $(pwd)/data:/data replay-api
```

---

## 11. Configuration Reference

All configuration can be set programmatically or via environment variables.

### SDK Configuration (`ReplayConfig`)

| Parameter | Env Variable | Default | Description |
|---|---|---|---|
| `storage_url` | `REPLAY_STORAGE_URL` | `sqlite:///replay.db` | Database URL |
| `service_name` | `REPLAY_SERVICE_NAME` | `"default"` | Tag on all traces |
| `enabled` | `REPLAY_ENABLED` | `"1"` (truthy) | Set `"0"` or `"false"` to disable |
| `batch_size` | `REPLAY_BATCH_SIZE` | `512` | Max spans per batch flush |
| `export_timeout_ms` | `REPLAY_EXPORT_TIMEOUT` | `5000` | Flush interval in ms |
| `console_export` | — | `False` | Print spans to stdout |

**Disabling tracing in tests:**
```bash
REPLAY_ENABLED=0 uv run pytest  # SDK becomes a no-op; zero overhead
```

### API Server Configuration (`ServerConfig`)

| Field | Default | Description |
|---|---|---|
| `host` | `"127.0.0.1"` | Bind address |
| `port` | `8000` | Port |
| `debug` | `False` | Enable FastAPI debug mode |
| `db_path` | `"replay.db"` | SQLite file path |

---

## 12. Testing Guide

### 12.1 Running Tests

```bash
# All tests
uv run pytest packages/ apps/ tests/ -v

# Single package
uv run pytest packages/core/ -v

# With coverage
uv run pytest packages/ apps/ tests/ --cov=packages --cov-report=term-missing

# Specific test file
uv run pytest packages/tracing/tests/test_batch.py -v
```

### 12.2 Writing Tests with `replay.testing`

The `replay.testing` package provides factories and fixtures:

```python
import pytest
from replay.testing import (
    SpanFactory,
    TraceFactory,
    PromptEventFactory,
    CollectorProcessor,
    assert_trace_valid,
    assert_span_has,
)
from replay.storage.sqlite import SQLiteBackend

@pytest.fixture
async def backend():
    async with SQLiteBackend(":memory:") as b:
        yield b

async def test_save_and_retrieve(backend):
    span = SpanFactory.build(name="my-op", attributes={"key": "val"})
    trace = TraceFactory.build(spans=[span])

    await backend.save_trace(trace)
    loaded = await backend.get_trace(trace.id)

    assert_trace_valid(loaded)
    assert_span_has(loaded.spans[0], name="my-op")
```

### 12.3 `CollectorProcessor` for Unit Tests

`CollectorProcessor` captures every span without writing to storage, making it perfect for unit tests of the tracer or SDK.

```python
from replay.testing import CollectorProcessor
from replay.tracing.tracer import Tracer

def test_decorator_creates_span():
    collector = CollectorProcessor()
    tracer = Tracer(service_name="test", processors=[collector])

    with tracer.start_span("test-op") as span:
        span.set_attribute("x", 1)

    assert len(collector.spans) == 1
    assert collector.spans[0].name == "test-op"
    assert collector.spans[0].attributes["x"] == 1
```

### 12.4 Test Configuration Notes

- **No `__init__.py` in test directories** — required for `--import-mode=importlib` to avoid conftest collisions across packages.
- **`asyncio_mode = "auto"`** — all async tests run automatically; no `@pytest.mark.asyncio` needed.
- **In-memory SQLite** — use `SQLiteBackend(":memory:")` for isolated, fast tests.
- **Manual storage init in API tests** — `httpx.ASGITransport` does not send ASGI lifespan events. Initialize storage explicitly in fixtures instead of relying on `app.lifespan`.

---

## 13. Security

The `replay.security` package provides automatic PII masking and secret redaction.

### Adding Security to the Pipeline

```python
from replay.security.processor import SecuritySpanProcessor

# Add BEFORE BatchSpanProcessor so secrets are redacted before storage
tracer = Tracer(
    service_name="my-service",
    processors=[
        SecuritySpanProcessor(),   # redacts secrets in span attributes
        BatchSpanProcessor(StorageExporter(backend)),
    ]
)
```

### What Gets Redacted

The `SecretMasker` applies regex patterns to all string attribute values:

| Pattern | Matches | Replacement |
|---|---|---|
| API keys | `sk-...`, `AKIA...`, etc. | `[REDACTED:api_key]` |
| JWT tokens | `eyJ...` | `[REDACTED:jwt]` |
| Bearer tokens | `Authorization: Bearer ...` | `[REDACTED:bearer]` |
| Generic secrets | `password: ...`, `token=...`, `key: ...` | `[REDACTED:secret]` |
| Credit cards | 16-digit card numbers | `[REDACTED:credit_card]` |
| Email addresses | `user@example.com` | `[REDACTED:email]` |

**Negative lookahead protection:** Already-redacted values (`[REDACTED:...]`) are never double-redacted.

### Custom Patterns

```python
import re
from replay.security.patterns import Pattern
from replay.security.masking import SecretMasker

masker = SecretMasker(extra_patterns=[
    Pattern(
        name="internal_user_id",
        regex=re.compile(r"usr_[a-zA-Z0-9]{20}"),
        replacement="[REDACTED:user_id]",
    )
])
```

---

## 14. OpenTelemetry Integration

The `replay.otel` package provides an OTel-compatible exporter that bridges the Replay SDK into existing OpenTelemetry infrastructure (Jaeger, Grafana Tempo, Honeycomb).

```python
from replay.otel import ReplaySpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# Bridge Replay spans into OTel
exporter = ReplaySpanExporter(backend=backend)
provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(exporter))
```

**W3C Traceparent propagation** is built into `TraceMiddleware` — it reads the `traceparent` header from incoming requests and links the span to the upstream trace context.

```python
# Inject traceparent header for outgoing calls
from replay.tracing.propagation import inject, extract

headers = {}
inject(headers)  # adds "traceparent" header with current trace context

# Extract from incoming headers
remote_ctx = extract({"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"})
```

---

## 15. Roadmap

| Version | Theme | Status |
|---|---|---|
| **V1** | Replay + Trace SDK | **Complete** |
| **V2** | AI Observability Platform | Planned |
| **V3** | Runtime Governance Infrastructure | Planned |
| **V4** | Trusted Runtime Layer for Autonomous Systems | Planned |

**V2 highlights:** Multi-agent trace correlation, execution graph visualization, ClickHouse backend for analytics at scale, Grafana dashboards.

**V3 highlights:** Policy enforcement on traces, audit logging, SLA monitoring, rate limiting per service/agent.

**V4 highlights:** Verifiable execution proofs, runtime attestation, supply chain integrity checks, autonomous agent governance.

---

## 16. Contributing

### Setup

```bash
git clone https://github.com/ramesh152/ai-runtime-replay-tracing-sdk
cd ai-runtime-replay-tracing-sdk
uv sync
```

### Before Every Commit

```bash
# Lint + format check
uv run ruff check . && uv run ruff format --check .

# Auto-fix lint
uv run ruff check --fix . && uv run ruff format .

# Type check (strict)
uv run mypy packages/ apps/

# Full test suite
uv run pytest packages/ apps/ tests/ -v
```

All three must pass with zero errors. PRs with failures will not be reviewed.

### Adding a New Package

1. Create `packages/<name>/` with the standard layout:
   ```
   packages/<name>/
   ├── pyproject.toml         # hatchling build + deps
   └── src/
       └── replay/
           └── <name>/
               ├── py.typed   # PEP 561 marker
               └── __init__.py
   ```
2. Add the package to `[tool.uv.workspace]` members in root `pyproject.toml`
3. Add `packages/<name>/src` to `mypy_path` in root `pyproject.toml`
4. Create `packages/<name>/tests/` (no `__init__.py`)

### Code Standards

- Type everything — mypy strict mode, no `Any` escapes without justification
- Use `StrEnum` for enums (not `str + Enum`)
- Use `typing.Self` for `__aenter__` return types on ABCs
- No comments unless the WHY is non-obvious
- Tests must use `--import-mode=importlib`; no `__init__.py` in `tests/`

---

## 17. Troubleshooting FAQ

**Q: `RuntimeError: ReplayClient not initialized`**  
A: You accessed `client.tracer` before calling `await client.initialize()` or entering the `async with` context. Use `async with ReplayClient.configure(...) as client:` to guarantee initialization.

---

**Q: `StorageError: FOREIGN KEY constraint failed` when saving events**  
A: This was a known issue in V0 of the schema. The V1 migration drops the FK from `raw_events`. If you have an old database, delete it and let the SDK recreate it, or run migrations manually via `SQLiteBackend.initialize()`.

---

**Q: `ValueError: Plugin already registered` when running pytest**  
A: You have `__init__.py` files inside `tests/` directories. Remove them. The root `pyproject.toml` already has `--import-mode=importlib` configured; without `__init__.py`, pytest uses file-path-based module identity.

---

**Q: `AttributeError: 'State' object has no attribute 'storage'` in API tests**  
A: `httpx.ASGITransport` does not send ASGI lifespan events (`lifespan.startup`). Initialize storage manually in your test fixture instead of relying on `app.lifespan`. See section 12.4.

---

**Q: My traces are empty — `list_traces()` returns `[]`**  
A: The `BatchSpanProcessor` flushes asynchronously. Call `await client.tracer.force_flush()` before querying storage to ensure all spans are written. Alternatively, `await client.shutdown()` (or exit the `async with` context) also flushes.

---

**Q: `get_client()` returns `None` inside `trace_prompt()`**  
A: You have not called `ReplayClient.configure()` yet, or you are calling `trace_prompt()` without passing `client=client` explicitly. Either configure a global client first, or pass `client=client` to `trace_prompt()`.

---

**Q: mypy reports `Source file found twice under different module names`**  
A: You added a new package but forgot to add its `src/` directory to `mypy_path` in `pyproject.toml`. Add `"packages/<name>/src"` to the `mypy_path` list.

---

**Q: Replay always shows `deterministic=False`**  
A: Check if your spans have time-varying attributes (e.g., current timestamps stored as attributes). Replay uses `FrozenClock` for span timing, but any `datetime.now()` call inside your business logic will differ. Store the original value as a span attribute and read it during replay.

---

**Q: `SpanStatus` shows `UNSET` for all spans**  
A: You are not calling `span.set_status(SpanStatus.OK)` in the happy path. The `@trace` and `@trace_async` decorators set this automatically, but manual `tracer.start_span()` calls do not. Add `span.set_status(SpanStatus.OK)` before exiting the context.

---

**Q: The `succeeded` field is missing from the JSON output of `ReplayResult`**  
A: `ReplayResult.succeeded` is a `@property`, not a Pydantic field. It does not appear in `result.model_dump()`. Check `result.error is None` and `result.replayed_trace is not None` directly.

---

**Q: How do I add a custom SpanProcessor (e.g., for alerting)?**

```python
from replay.tracing.processor import SpanProcessor
from replay.core.models import Span

class AlertingProcessor(SpanProcessor):
    def on_end(self, span: Span) -> None:
        if span.status.value == "ERROR":
            send_alert(f"Span {span.name!r} failed: {span.status_message}")
```

Pass it to `Tracer(processors=[AlertingProcessor(), BatchSpanProcessor(...)])`. The `on_end` method is called synchronously in the hot path — keep it fast, or schedule async work with `asyncio.create_task()`.

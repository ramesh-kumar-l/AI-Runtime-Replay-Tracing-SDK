# The Middleware Pattern That Powers Every Observability SDK: Building a SpanProcessor Pipeline in Python

*A deep dive into the composable processor architecture at the heart of OpenTelemetry, Jaeger, and Zipkin — and how I implemented it from scratch in 200 lines of Python.*

---

If you've ever prepared for a distributed systems design interview at a FAANG company, you've probably been asked: "Design a distributed tracing system." The interviewer expects you to talk about trace propagation, span collection, sampling, and export. But the question they're really asking — the one that separates senior candidates from the rest — is: **how do you make the tracing pipeline composable?**

The answer is the SpanProcessor pattern. It's the design at the heart of Google's Dapper, OpenTelemetry, Uber's Jaeger, and Twitter's Zipkin. I implemented it from scratch in the AI Runtime Replay + Tracing SDK, and this post walks through every layer.

---

## What Is a SpanProcessor?

A `SpanProcessor` is a middleware hook that is called at two points in a span's lifecycle:
1. **`on_start`** — immediately when the span is created
2. **`on_end`** — after the span is finalized (immutable)

Multiple processors form a pipeline. Each processor receives the span and can transform it, forward it, buffer it, drop it, or fire off a side effect.

```python
from abc import ABC, abstractmethod
from replay.core.models import Span
from replay.tracing.span import LiveSpan

class SpanProcessor(ABC):
    """Hooks called at span lifecycle events."""

    def on_start(self, span: LiveSpan) -> None:  # noqa: B027
        """Called when span starts. Default: no-op."""

    @abstractmethod
    def on_end(self, span: Span) -> None:
        """Called once span is finalized. Must be implemented."""

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        """Flush buffered spans. Returns True if successful."""
        return True

    async def shutdown(self) -> None:  # noqa: B027
        """Cleanup. Called once at tracer shutdown."""
```

Two design choices worth noting:

**`on_start` and `shutdown` are no-ops by default, not abstract.** Processors that only need `on_end` (the majority) don't have to implement the others. The `# noqa: B027` suppresses ruff's B027 rule, which flags empty methods in ABCs — the no-op default is intentional here, not an error.

**`on_end` receives an immutable `Span`, not a mutable `LiveSpan`.** Once a span ends, its data is frozen (Pydantic `model_config = ConfigDict(frozen=True)`). Processors can read and transform span data but cannot modify the original. This prevents bugs where a downstream processor's mutation affects another processor.

---

## The CompositeSpanProcessor: Fan-Out

The simplest multi-processor implementation is a fan-out:

```python
class CompositeSpanProcessor(SpanProcessor):
    """Fans out lifecycle events to a list of child processors."""

    def __init__(self, processors: list[SpanProcessor]) -> None:
        self._processors = list(processors)

    def on_start(self, span: LiveSpan) -> None:
        for p in self._processors:
            p.on_start(span)

    def on_end(self, span: Span) -> None:
        for p in self._processors:
            p.on_end(span)

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        results = [await p.force_flush(timeout_ms) for p in self._processors]
        return all(results)

    async def shutdown(self) -> None:
        for p in self._processors:
            await p.shutdown()
```

This is Chain of Responsibility meets Observer: each processor gets the same span, in registration order. The tracer holds one `CompositeSpanProcessor` and delegates everything to it.

The Tracer wires it together:

```python
class Tracer:
    def __init__(
        self,
        service_name: str = "default",
        processors: list[SpanProcessor] | None = None,
    ) -> None:
        self._service_name = service_name
        self._processor = CompositeSpanProcessor(processors or [])
```

To add a processor: `Tracer(processors=[SecuritySpanProcessor(), BatchSpanProcessor(...)])`. Processors are called in order. This order matters — more on that below.

---

## Processor 1: SecuritySpanProcessor — PII Redaction

The first processor in any production pipeline should be the security processor. It runs before anything is stored.

```python
from replay.security.masking import SecretMasker
from replay.tracing.processor import SpanProcessor
from replay.core.models import Span

class SecuritySpanProcessor(SpanProcessor):
    """Redacts PII and secrets from span attributes before export."""

    def __init__(self) -> None:
        self._masker = SecretMasker()

    def on_end(self, span: Span) -> None:
        # Span is frozen — we create a new one with redacted attributes
        redacted_attrs = {
            k: self._masker.mask(str(v)) if isinstance(v, str) else v
            for k, v in span.attributes.items()
        }
        # In practice, the Tracer passes a mutable copy to processors
        # before freezing — this is simplified for clarity
        span.attributes.update(redacted_attrs)
```

The `SecretMasker` applies regex patterns in order:

```python
import re
from dataclasses import dataclass

@dataclass
class Pattern:
    name: str
    regex: re.Pattern[str]
    replacement: str

PATTERNS: list[Pattern] = [
    Pattern("openai_api_key",
            re.compile(r"sk-[a-zA-Z0-9]{20,}"),
            "[REDACTED:api_key]"),
    Pattern("aws_access_key",
            re.compile(r"AKIA[0-9A-Z]{16}"),
            "[REDACTED:api_key]"),
    Pattern("jwt_token",
            re.compile(r"eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+"),
            "[REDACTED:jwt]"),
    # Negative lookahead: don't re-redact already-redacted values
    Pattern("generic_secret",
            re.compile(r"(?i)(?:password|secret|token|key|auth)\s*[:=]\s*(?!\[REDACTED)\S+"),
            "[REDACTED:secret]"),
]
```

The `(?!\[REDACTED)` negative lookahead on the `generic_secret` pattern is critical. Without it, a value already redacted as `[REDACTED:api_key]` gets matched by the generic pattern (because the key name contains "key") and becomes `[REDACTED:secret]` — overwriting the more specific tag.

**Why order matters:** The `SecuritySpanProcessor` must be first in the processor chain. If it runs after `BatchSpanProcessor`, spans are already queued for storage before secrets are redacted. You'd need to redact at the storage layer too, which breaks the single-responsibility principle.

```python
# Correct order: security BEFORE batch
tracer = Tracer(processors=[
    SecuritySpanProcessor(),   # ← first: redact secrets
    BatchSpanProcessor(        # ← second: buffer and flush
        StorageExporter(backend)
    ),
])
```

---

## Processor 2: BatchSpanProcessor — Async Buffering

The `BatchSpanProcessor` solves a fundamental tension: the span lifecycle is synchronous (user code ends a span, `on_end` is called inline), but storage is async. You can't `await` inside `on_end`.

The solution: buffer spans in a queue; flush asynchronously in the background.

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
        try:
            loop = asyncio.get_running_loop()
            self._flush_task = loop.create_task(self._flush_loop())
        except RuntimeError:
            pass  # No loop yet; starts on first on_end

    def on_end(self, span: Span) -> None:
        # Zero I/O. Adds to in-memory queue. Returns immediately.
        try:
            self._queue.put_nowait(span)
        except asyncio.QueueFull:
            pass  # Drop under extreme pressure — never block caller

        # Start flush loop if not running
        if self._flush_task is None or self._flush_task.done():
            try:
                loop = asyncio.get_running_loop()
                self._flush_task = loop.create_task(self._flush_loop())
            except RuntimeError:
                pass

        # Immediate flush if batch is full
        if self._queue.qsize() >= self._max_batch_size:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._drain())  # noqa: RUF006
            except RuntimeError:
                pass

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

    async def shutdown(self) -> None:
        self._shutdown = True
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
        await self._drain()         # Flush remaining spans
        await self._exporter.shutdown()  # Propagate shutdown
```

Two subtle design choices:

**`put_nowait()` with drop on full, not `put()` with blocking.** If the queue is full (unusual — it holds 512 spans), the caller would block if we used `await queue.put()`. We drop instead, because blocking user code is worse than losing a span.

**`_drain()` is separate from `_flush_loop()`.** `force_flush()` calls `_drain()` directly (bypassing the sleep timer) to guarantee all spans are written before querying storage in tests.

---

## Processor 3: StorageExporter — Async Task Management

The `StorageExporter` is the final processor in the chain. It persists each span to the `StorageBackend`.

```python
class StorageExporter(SpanProcessor):
    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._pending: list[asyncio.Task[None]] = []

    def on_end(self, span: Span) -> None:
        trace = Trace(id=span.trace_id, root_span_id=span.id, spans=[span])
        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self._backend.save_trace(trace))
            self._pending.append(task)
            task.add_done_callback(self._pending.remove)
        except RuntimeError:
            # Synchronous caller — run blocking
            asyncio.run(self._backend.save_trace(trace))

    async def shutdown(self) -> None:
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
```

The task tracking pattern (`self._pending` + `add_done_callback(self._pending.remove)` + `asyncio.gather` in `shutdown()`) prevents the most common async resource leak: a storage write that outlives the database connection.

Without tracking, this happens at shutdown:
```
ValueError: no active connection
```
because `backend.close()` runs before the pending write tasks complete.

---

## Writing a Custom Processor

The real power of the pipeline is extensibility. Here's a production-ready alerting processor that sends a notification when any span fails:

```python
import httpx
from replay.core.models import Span
from replay.tracing.processor import SpanProcessor

class AlertingProcessor(SpanProcessor):
    """Sends a webhook notification for any ERROR span."""

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url
        self._pending: list[asyncio.Task[None]] = []

    def on_end(self, span: Span) -> None:
        if span.status.value != "ERROR":
            return
        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self._send_alert(span))
            self._pending.append(task)
            task.add_done_callback(self._pending.remove)
        except RuntimeError:
            pass  # No event loop — skip alert in sync context

    async def _send_alert(self, span: Span) -> None:
        async with httpx.AsyncClient() as client:
            await client.post(self._webhook_url, json={
                "span_name": span.name,
                "trace_id": span.trace_id,
                "error": span.status_message,
                "duration_ms": span.duration_ms,
            })

    async def shutdown(self) -> None:
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
```

Add it to the pipeline:

```python
tracer = Tracer(processors=[
    SecuritySpanProcessor(),
    AlertingProcessor(webhook_url="https://hooks.slack.com/services/..."),
    BatchSpanProcessor(StorageExporter(backend)),
])
```

The alerting processor fires before the span is persisted — so you get notified immediately, not after the next flush cycle.

---

## How This Compares to OpenTelemetry

The OTel Python SDK implements the same pattern:

```python
# OTel SDK (simplified)
class SpanProcessor(ABC):
    def on_start(self, span: Span, parent_context: Context | None) -> None: ...
    def on_end(self, span: ReadableSpan) -> None: ...
    def shutdown(self) -> SpanExportResult: ...
    def force_flush(self, timeout_millis: int = 30000) -> bool: ...
```

The differences are in scope, not architecture:
- OTel's processor takes a `Context` on `on_start` for distributed trace propagation
- OTel's exporter is separate from the processor (the SDK has a `SpanExporter` interface)
- OTel supports sampling decisions at the processor layer

The bridge between this SDK and OTel is `ReplaySpanExporter`, which adapts the Replay `SpanProcessor` interface to OTel's `SpanExporter`. This means you can pipe Replay traces into Jaeger, Grafana Tempo, or any OTel-compatible backend.

---

## The System Design Interview Angle

If I were answering "design a distributed tracing SDK" in an interview, the processor pipeline is the component I'd spend the most time on — and here's why:

The naive design has a single tracing library that captures spans and writes them to storage. It works until:
- You need to add PII redaction (now you modify the core write path)
- You need sampling (now you modify the core write path again)
- You need to send spans to two backends (now you have branching logic)
- You need custom alerting (now the core is polluted with application concerns)

The processor pipeline solves all of this through composition. New requirements become new processors. The core never changes. This is the Open/Closed Principle applied to observability.

Google's Dapper paper describes the same architecture. Uber's Jaeger has a nearly identical `SpanProcessor` interface. OpenTelemetry standardized it across every language. If you understand the SpanProcessor pattern, you understand how production tracing works at every major tech company.

---

## Key Takeaways

- **SpanProcessor is the Chain of Responsibility pattern applied to observability** — each processor sees the same span and can transform, buffer, or forward it.
- **Order matters:** Security processors must run before storage processors. An unordered pipeline can store secrets or send unredacted data to alerting.
- **The hot path must never block:** `on_end()` is synchronous; any I/O must be scheduled as an async task or queued for background processing.
- **Track async tasks explicitly:** fire-and-forget `create_task()` calls that outlive the event loop cause `ValueError: no active connection`. Track them in `self._pending` and drain on `shutdown()`.
- **Composability is the whole point:** custom processors (alerting, sampling, cost tracking) add behavior without modifying the core. This is why OTel, Jaeger, and Zipkin all use the same pattern.

---

**GitHub:** [AI Runtime Replay + Tracing SDK](https://github.com/ramesh152/ai-runtime-replay-tracing-sdk)

V2 will add a `SamplingProcessor` (head-based and tail-based sampling) and a `MetricsProcessor` that aggregates span data into histograms for Prometheus. Follow the repo for updates.

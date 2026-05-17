"""Built-in span exporters."""

from __future__ import annotations

import asyncio
import json

from replay.core.models import Span, Trace
from replay.storage.base import StorageBackend
from replay.tracing.processor import SpanProcessor


class ConsoleExporter(SpanProcessor):
    """Prints completed spans to stdout as pretty JSON — useful during development."""

    def on_end(self, span: Span) -> None:
        data = {
            "trace_id": span.trace_id,
            "span_id": span.id,
            "name": span.name,
            "status": span.status.value,
            "duration_ms": span.duration_ms,
            "attributes": span.attributes,
        }
        print(f"[replay] span: {json.dumps(data, default=str)}")


class StorageExporter(SpanProcessor):
    """Buffers completed spans and flushes them to a StorageBackend as complete Traces.

    Each span is stored individually as a single-span trace. This exporter is
    intended to be wrapped in a BatchSpanProcessor for production use.
    """

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._pending: list[asyncio.Task[None]] = []

    def on_end(self, span: Span) -> None:
        trace = Trace(
            id=span.trace_id,
            root_span_id=span.id,
            spans=[span],
        )
        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(self._backend.save_trace(trace))
            self._pending.append(task)
            task.add_done_callback(self._pending.remove)
        except RuntimeError:
            # No running event loop — caller is synchronous; run blocking.
            asyncio.run(self._backend.save_trace(trace))

    async def flush_trace(self, trace: Trace) -> None:
        await self._backend.save_trace(trace)

    async def shutdown(self) -> None:
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)

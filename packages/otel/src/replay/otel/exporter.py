"""ReplaySpanExporter — exports OTel spans into the Replay storage backend.

Install with::

    pip install replay-sdk[otel]
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import TYPE_CHECKING

from replay.core.models import Trace
from replay.otel.bridge import convert_span
from replay.storage.base import StorageBackend

if TYPE_CHECKING:
    from opentelemetry.sdk.trace import ReadableSpan
    from opentelemetry.sdk.trace.export import SpanExportResult


class ReplaySpanExporter:
    """OTel SpanExporter that saves spans to replay storage.

    Usage::

        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from replay.otel.exporter import ReplaySpanExporter
        from replay.storage.sqlite import SQLiteBackend

        backend = SQLiteBackend("replay.db")
        exporter = ReplaySpanExporter(backend)
        provider = TracerProvider()
        provider.add_span_processor(BatchSpanProcessor(exporter))
    """

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        from opentelemetry.sdk.trace.export import SpanExportResult

        try:
            for otel_span in spans:
                replay_span = convert_span(otel_span)
                trace = Trace(
                    id=replay_span.trace_id,
                    root_span_id=replay_span.id,
                    spans=[replay_span],
                )
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(self._backend.save_trace(trace))  # noqa: RUF006
                except RuntimeError:
                    asyncio.run(self._backend.save_trace(trace))
            return SpanExportResult.SUCCESS
        except Exception:
            return SpanExportResult.FAILURE

    def shutdown(self) -> None:
        pass

    def force_flush(self, timeout_millis: int = 5000) -> bool:
        return True

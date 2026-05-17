import asyncio

import pytest

from replay.core.models import Span
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.tracing.batch import BatchSpanProcessor
from replay.tracing.processor import SpanProcessor


class _Collector(SpanProcessor):
    def __init__(self) -> None:
        self.spans: list[Span] = []

    def on_end(self, span: Span) -> None:
        self.spans.append(span)


def _make_span() -> Span:
    return Span(
        id=generate_span_id(),
        trace_id=generate_trace_id(),
        name="test",
        start_time=utcnow(),
        end_time=utcnow(),
    )


async def test_batch_force_flush_exports_spans() -> None:
    collector = _Collector()
    processor = BatchSpanProcessor(collector, schedule_delay_ms=60000)
    for _ in range(5):
        processor.on_end(_make_span())
    flushed = await processor.force_flush(timeout_ms=2000)
    assert flushed
    assert len(collector.spans) == 5


async def test_batch_shutdown_flushes_remaining() -> None:
    collector = _Collector()
    processor = BatchSpanProcessor(collector, schedule_delay_ms=60000)
    for _ in range(3):
        processor.on_end(_make_span())
    await processor.shutdown()
    assert len(collector.spans) == 3


async def test_batch_empty_force_flush_succeeds() -> None:
    collector = _Collector()
    processor = BatchSpanProcessor(collector)
    assert await processor.force_flush() is True

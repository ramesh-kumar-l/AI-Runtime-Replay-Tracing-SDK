"""pytest fixtures for the Replay SDK.

Import in your conftest.py::

    from replay.testing.fixtures import *
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest

from replay.core.models import Span, Trace
from replay.storage.sqlite import SQLiteBackend
from replay.testing.factories import SpanFactory, TraceFactory
from replay.tracing.processor import SpanProcessor
from replay.tracing.tracer import Tracer


class CollectorProcessor(SpanProcessor):
    """A SpanProcessor that collects all spans for assertion."""

    def __init__(self) -> None:
        self.spans: list[Span] = []

    def on_end(self, span: Span) -> None:
        self.spans.append(span)

    def clear(self) -> None:
        self.spans.clear()


@pytest.fixture
async def tmp_backend(tmp_path: Path) -> AsyncGenerator[SQLiteBackend, None]:
    """A temporary SQLiteBackend backed by a temp file."""
    async with SQLiteBackend(tmp_path / "test_replay.db") as backend:
        yield backend


@pytest.fixture
def span_collector() -> CollectorProcessor:
    return CollectorProcessor()


@pytest.fixture
def test_tracer(span_collector: CollectorProcessor) -> Tracer:
    return Tracer(service_name="test", processors=[span_collector])


@pytest.fixture
def sample_trace() -> Trace:
    return TraceFactory.create(service_name="fixture-svc", span_count=3)


@pytest.fixture
def sample_span() -> Span:
    return SpanFactory.create()

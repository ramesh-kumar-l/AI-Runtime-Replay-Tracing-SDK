from datetime import timedelta

import pytest

from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.storage.sqlite import SQLiteBackend


@pytest.fixture
async def backend(tmp_path):
    async with SQLiteBackend(tmp_path / "re.db") as b:
        yield b


@pytest.fixture
def sample_trace():
    trace_id = generate_trace_id()
    t0 = utcnow()
    root = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="root",
        start_time=t0,
        end_time=t0 + timedelta(seconds=1),
    )
    child = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="child",
        parent_span_id=root.id,
        start_time=t0 + timedelta(milliseconds=100),
        end_time=t0 + timedelta(milliseconds=500),
    )
    return Trace(
        id=trace_id,
        root_span_id=root.id,
        spans=[root, child],
        metadata=TraceMetadata(service_name="test"),
    )

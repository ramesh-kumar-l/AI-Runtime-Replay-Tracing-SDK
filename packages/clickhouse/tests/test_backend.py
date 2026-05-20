"""Integration tests for ClickHouseBackend.

These tests require a running ClickHouse instance and are skipped by default
in CI.  Set the CLICKHOUSE_HOST environment variable to enable them.

    CLICKHOUSE_HOST=localhost pytest packages/clickhouse/tests/ -m integration
"""

import os

import pytest

from replay.core.enums import SpanStatus
from replay.core.events import PromptEvent, TokenUsage
from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow

CH_HOST = os.environ.get("CLICKHOUSE_HOST", "")

pytestmark = pytest.mark.skipif(
    not CH_HOST,
    reason="CLICKHOUSE_HOST not set — skipping ClickHouse integration tests",
)


@pytest.fixture
async def backend():
    from replay.clickhouse.backend import ClickHouseBackend

    b = ClickHouseBackend(
        host=CH_HOST,
        database="replay_test",
    )
    await b.initialize()
    yield b
    await b.close()


def make_trace(service: str = "svc-test") -> Trace:
    tid = generate_trace_id()
    span = Span(
        trace_id=tid,
        name="root",
        start_time=utcnow(),
        end_time=utcnow(),
    )
    return Trace(
        id=tid,
        root_span_id=span.id,
        spans=[span],
        metadata=TraceMetadata(service_name=service),
    )


async def test_save_and_get_trace(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    fetched = await backend.get_trace(trace.id)
    assert fetched is not None
    assert fetched.id == trace.id
    assert len(fetched.spans) == 1


async def test_list_traces(backend) -> None:
    for _ in range(3):
        await backend.save_trace(make_trace())
    traces = await backend.list_traces(limit=10)
    assert len(traces) >= 3


async def test_count_traces(backend) -> None:
    before = await backend.count_traces()
    await backend.save_trace(make_trace())
    after = await backend.count_traces()
    assert after >= before + 1


async def test_delete_trace(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    deleted = await backend.delete_trace(trace.id)
    assert deleted is True
    fetched = await backend.get_trace(trace.id)
    assert fetched is None


async def test_delete_nonexistent(backend) -> None:
    deleted = await backend.delete_trace(generate_trace_id())
    assert deleted is False


async def test_save_and_get_event(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    span_id = trace.spans[0].id
    event = PromptEvent(
        trace_id=trace.id,
        span_id=span_id,
        model="claude-3-5-sonnet",
        prompt="Hello",
        response="World",
        token_usage=TokenUsage(prompt_tokens=5, completion_tokens=3, total_tokens=8),
    )
    await backend.save_event(event)
    events = await backend.get_events(trace.id)
    assert len(events) >= 1


async def test_filter_by_service(backend) -> None:
    await backend.save_trace(make_trace(service="svc-alpha"))
    await backend.save_trace(make_trace(service="svc-beta"))
    alpha_traces = await backend.list_traces(service_name="svc-alpha")
    assert all(t.metadata.service_name == "svc-alpha" for t in alpha_traces)

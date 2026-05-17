import asyncio

from replay.core.events import PromptEvent, ToolCallEvent
from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


def make_trace(service: str = "svc") -> Trace:
    trace_id = generate_trace_id()
    span = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="root",
        start_time=utcnow(),
        end_time=utcnow(),
    )
    return Trace(
        id=trace_id,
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


async def test_get_nonexistent_trace_returns_none(backend) -> None:
    result = await backend.get_trace("nonexistent" * 2 + "aa")
    assert result is None


async def test_upsert_trace(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    await backend.save_trace(trace)  # second call should not raise
    count = await backend.count_traces()
    assert count == 1


async def test_list_traces_pagination(backend) -> None:
    for _ in range(5):
        await backend.save_trace(make_trace())
    page1 = await backend.list_traces(limit=3, offset=0)
    page2 = await backend.list_traces(limit=3, offset=3)
    assert len(page1) == 3
    assert len(page2) == 2


async def test_list_traces_filter_by_service(backend) -> None:
    await backend.save_trace(make_trace("svc-a"))
    await backend.save_trace(make_trace("svc-a"))
    await backend.save_trace(make_trace("svc-b"))
    results = await backend.list_traces(service_name="svc-a")
    assert all(t.metadata.service_name == "svc-a" for t in results)
    assert len(results) == 2


async def test_delete_trace(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    deleted = await backend.delete_trace(trace.id)
    assert deleted
    assert await backend.get_trace(trace.id) is None


async def test_delete_nonexistent_trace(backend) -> None:
    assert not await backend.delete_trace("doesnotexist" * 2 + "aa")


async def test_save_and_get_events(backend) -> None:
    trace = make_trace()
    await backend.save_trace(trace)
    span_id = trace.spans[0].id

    evt = PromptEvent(
        trace_id=trace.id,
        span_id=span_id,
        model="gpt-4",
        prompt="Hello",
        response="Hi!",
    )
    await backend.save_event(evt)
    events = await backend.get_events(trace.id)
    assert len(events) == 1
    assert isinstance(events[0], PromptEvent)


async def test_get_events_filtered_by_span(backend) -> None:
    trace = make_trace()
    span_a_id = trace.spans[0].id

    # Add a second span
    from replay.core.models import Span

    span_b = Span(
        id=generate_span_id(),
        trace_id=trace.id,
        name="span_b",
        start_time=utcnow(),
        end_time=utcnow(),
    )
    trace = Trace(
        id=trace.id,
        root_span_id=span_a_id,
        spans=[*trace.spans, span_b],
        metadata=trace.metadata,
        created_at=trace.created_at,
    )
    await backend.save_trace(trace)

    await backend.save_event(
        PromptEvent(trace_id=trace.id, span_id=span_a_id, model="m", prompt="p")
    )
    await backend.save_event(
        ToolCallEvent(trace_id=trace.id, span_id=span_b.id, tool_name="t")
    )

    only_a = await backend.get_events(trace.id, span_id=span_a_id)
    assert len(only_a) == 1


async def test_concurrent_writes(backend) -> None:
    traces = [make_trace() for _ in range(10)]
    await asyncio.gather(*[backend.save_trace(t) for t in traces])
    count = await backend.count_traces()
    assert count == 10

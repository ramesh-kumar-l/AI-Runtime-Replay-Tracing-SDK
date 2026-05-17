from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from replay.core.models import Span, Trace
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


def make_span(trace_id: str, parent_id: str | None = None, name: str = "test") -> Span:
    return Span(
        trace_id=trace_id,
        parent_span_id=parent_id,
        name=name,
        start_time=utcnow(),
        end_time=utcnow(),
    )


def test_span_frozen() -> None:
    span = make_span("abc" * 10 + "ab")
    with pytest.raises(ValidationError):
        span.name = "changed"  # type: ignore[misc]


def test_span_duration_ms() -> None:
    from datetime import timedelta

    start = datetime(2024, 1, 1, tzinfo=UTC)
    end = start + timedelta(milliseconds=500)
    span = Span(
        id=generate_span_id(),
        trace_id=generate_trace_id(),
        name="dur",
        start_time=start,
        end_time=end,
    )
    assert span.duration_ms == pytest.approx(500.0)


def test_span_no_end_has_no_duration() -> None:
    span = Span(
        trace_id=generate_trace_id(),
        name="open",
        start_time=utcnow(),
    )
    assert span.duration_ms is None


def test_trace_validates_root_span_exists() -> None:
    trace_id = generate_trace_id()
    span = make_span(trace_id, name="root")
    trace = Trace(id=trace_id, root_span_id=span.id, spans=[span])
    assert trace.root_span is not None
    assert trace.root_span.id == span.id


def test_trace_invalid_root_span_id() -> None:
    trace_id = generate_trace_id()
    span = make_span(trace_id)
    with pytest.raises(ValueError, match="root_span_id"):
        Trace(id=trace_id, root_span_id="nonexistent", spans=[span])


def test_trace_get_span() -> None:
    trace_id = generate_trace_id()
    span = make_span(trace_id)
    trace = Trace(id=trace_id, root_span_id=span.id, spans=[span])
    assert trace.get_span(span.id) is span
    assert trace.get_span("nope") is None


def test_trace_get_children() -> None:
    trace_id = generate_trace_id()
    root = make_span(trace_id, name="root")
    child1 = make_span(trace_id, parent_id=root.id, name="child1")
    child2 = make_span(trace_id, parent_id=root.id, name="child2")
    grandchild = make_span(trace_id, parent_id=child1.id, name="grandchild")
    trace = Trace(
        id=trace_id, root_span_id=root.id, spans=[root, child1, child2, grandchild]
    )
    children = trace.get_children(root.id)
    assert {c.id for c in children} == {child1.id, child2.id}


def test_trace_duration_ms() -> None:
    from datetime import timedelta

    start = datetime(2024, 1, 1, tzinfo=UTC)
    end = start + timedelta(seconds=2)
    trace_id = generate_trace_id()
    root = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="root",
        start_time=start,
        end_time=end,
    )
    trace = Trace(id=trace_id, root_span_id=root.id, spans=[root])
    assert trace.duration_ms == pytest.approx(2000.0)


def test_trace_json_roundtrip() -> None:
    trace_id = generate_trace_id()
    span = make_span(trace_id)
    trace = Trace(id=trace_id, root_span_id=span.id, spans=[span])
    json_str = trace.model_dump_json()
    restored = Trace.model_validate_json(json_str)
    assert restored.id == trace.id
    assert len(restored.spans) == 1

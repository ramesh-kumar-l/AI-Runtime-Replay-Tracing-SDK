"""Custom assertion helpers for trace/span testing."""

from __future__ import annotations

from replay.core.enums import SpanStatus
from replay.core.models import Span, Trace


def assert_trace_valid(trace: Trace) -> None:
    assert trace.id, "Trace must have an ID"
    assert trace.root_span_id, "Trace must have a root_span_id"
    assert trace.root_span is not None, "root_span_id must resolve to an actual span"
    for span in trace.spans:
        assert span.trace_id == trace.id, f"Span {span.id} has wrong trace_id"


def assert_span_has(
    span: Span,
    *,
    name: str | None = None,
    status: SpanStatus | None = None,
    attribute: str | None = None,
    attribute_value: object = None,
) -> None:
    if name is not None:
        assert span.name == name, f"Expected span name {name!r}, got {span.name!r}"
    if status is not None:
        assert span.status == status, f"Expected status {status!r}, got {span.status!r}"
    if attribute is not None:
        assert attribute in span.attributes, f"Span missing attribute {attribute!r}"
        if attribute_value is not None:
            assert span.attributes[attribute] == attribute_value, (
                f"Attribute {attribute!r}: expected {attribute_value!r}, "
                f"got {span.attributes[attribute]!r}"
            )


def assert_spans_ordered_by_time(spans: list[Span]) -> None:
    for i in range(1, len(spans)):
        assert spans[i].start_time >= spans[i - 1].start_time, (
            f"Spans not ordered: {spans[i - 1].name} starts after {spans[i].name}"
        )

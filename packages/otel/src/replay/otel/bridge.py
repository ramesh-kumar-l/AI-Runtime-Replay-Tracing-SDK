"""OTel → replay.core model converter.

Converts OpenTelemetry ReadableSpan objects to replay.core.Span for storage
and replay. This bridge enables OTel-instrumented applications to use the
Replay SDK without changing their instrumentation code.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from replay.core.enums import SpanKind, SpanStatus
from replay.core.models import Span, SpanEvent

if TYPE_CHECKING:
    pass  # avoid circular imports from otel SDK


def otel_ns_to_datetime(ns: int) -> datetime:
    return datetime.fromtimestamp(ns / 1e9, tz=UTC)


def convert_span(otel_span: Any) -> Span:
    """Convert an opentelemetry.sdk.trace.ReadableSpan to a replay.core.Span.

    .. note::
        This function requires opentelemetry-sdk to be installed.
    """
    trace_id_hex = format(otel_span.context.trace_id, "032x")
    span_id_hex = format(otel_span.context.span_id, "016x")
    parent_span_id: str | None = None
    if otel_span.parent:
        parent_span_id = format(otel_span.parent.span_id, "016x")

    kind_map = {
        0: SpanKind.INTERNAL,
        1: SpanKind.SERVER,
        2: SpanKind.CLIENT,
        3: SpanKind.PRODUCER,
        4: SpanKind.CONSUMER,
    }
    kind = kind_map.get(int(otel_span.kind), SpanKind.INTERNAL)

    status_map = {
        0: SpanStatus.UNSET,
        1: SpanStatus.OK,
        2: SpanStatus.ERROR,
    }
    status = status_map.get(int(otel_span.status.status_code), SpanStatus.UNSET)

    events = [
        SpanEvent(
            name=e.name,
            timestamp=otel_ns_to_datetime(e.timestamp),
            attributes=dict(e.attributes or {}),
        )
        for e in (otel_span.events or [])
    ]

    return Span(
        id=span_id_hex,
        trace_id=trace_id_hex,
        parent_span_id=parent_span_id,
        name=otel_span.name,
        kind=kind,
        start_time=otel_ns_to_datetime(otel_span.start_time),
        end_time=otel_ns_to_datetime(otel_span.end_time)
        if otel_span.end_time
        else None,
        status=status,
        status_message=otel_span.status.description,
        attributes=dict(otel_span.attributes or {}),
        events=events,
    )

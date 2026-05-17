"""Converts between Pydantic models and SQLite row representations (JSON blobs)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from replay.core.enums import EventType, SpanKind, SpanStatus
from replay.core.events import BaseEvent, MemoryEvent, PromptEvent, ToolCallEvent
from replay.core.models import Span, SpanEvent, Trace, TraceMetadata


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


# ---------------------------------------------------------------------------
# Span serialisation
# ---------------------------------------------------------------------------


def span_to_row(span: Span) -> tuple[Any, ...]:
    return (
        span.id,
        span.trace_id,
        span.parent_span_id,
        span.name,
        span.kind.value,
        span.start_time.isoformat(),
        _iso(span.end_time),
        span.status.value,
        span.status_message,
        json.dumps(span.attributes),
        json.dumps([e.model_dump(mode="json") for e in span.events]),
    )


def row_to_span(row: Any) -> Span:
    (
        sid,
        trace_id,
        parent_span_id,
        name,
        kind,
        start_time,
        end_time,
        status,
        status_message,
        attributes_json,
        events_json,
    ) = row
    events = [SpanEvent(**e) for e in json.loads(events_json)]
    return Span(
        id=sid,
        trace_id=trace_id,
        parent_span_id=parent_span_id,
        name=name,
        kind=SpanKind(kind),
        start_time=_parse_dt(start_time),  # type: ignore[arg-type]
        end_time=_parse_dt(end_time),
        status=SpanStatus(status),
        status_message=status_message,
        attributes=json.loads(attributes_json),
        events=events,
    )


# ---------------------------------------------------------------------------
# Trace serialisation
# ---------------------------------------------------------------------------


def trace_to_rows(trace: Trace) -> tuple[tuple[Any, ...], list[tuple[Any, ...]]]:
    """Returns (trace_row, [span_rows])."""
    from replay.core.utils import utcnow

    now = utcnow().isoformat()
    trace_row = (
        trace.id,
        trace.root_span_id,
        json.dumps(trace.metadata.model_dump(mode="json")),
        trace.created_at.isoformat(),
        now,
        trace.schema_version,
    )
    span_rows = [span_to_row(s) for s in trace.spans]
    return trace_row, span_rows


def rows_to_trace(trace_row: Any, span_rows: list[Any]) -> Trace:
    (tid, root_span_id, metadata_json, created_at, _updated_at, schema_version) = (
        trace_row
    )
    metadata = TraceMetadata(**json.loads(metadata_json))
    spans = [row_to_span(r) for r in span_rows]
    return Trace(
        id=tid,
        root_span_id=root_span_id,
        spans=spans,
        metadata=metadata,
        created_at=_parse_dt(created_at),  # type: ignore[arg-type]
        schema_version=schema_version,
    )


# ---------------------------------------------------------------------------
# Event serialisation
# ---------------------------------------------------------------------------

_EVENT_CLASS_MAP: dict[str, type[BaseEvent]] = {
    EventType.PROMPT.value: PromptEvent,
    EventType.TOOL_CALL.value: ToolCallEvent,
    EventType.MEMORY_READ.value: MemoryEvent,
    EventType.MEMORY_WRITE.value: MemoryEvent,
}


def event_to_row(event: BaseEvent) -> tuple[Any, ...]:
    return (
        event.id,
        event.trace_id,
        event.span_id,
        event.event_type.value,
        event.model_dump_json(),
        event.timestamp.isoformat(),
    )


def row_to_event(row: Any) -> BaseEvent:
    (_id, _trace_id, _span_id, event_type_str, payload_json, _timestamp) = row
    cls = _EVENT_CLASS_MAP.get(event_type_str, BaseEvent)
    return cls.model_validate_json(payload_json)

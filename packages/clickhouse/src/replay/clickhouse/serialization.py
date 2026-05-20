"""Serialization between Pydantic models and ClickHouse row tuples."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from replay.core.enums import EventType, SpanKind, SpanStatus
from replay.core.events import BaseEvent, MemoryEvent, PromptEvent, ToolCallEvent
from replay.core.models import Span, SpanEvent, Trace, TraceMetadata


def _parse_dt(v: Any) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=UTC)
    dt = datetime.fromisoformat(str(v))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# ---------------------------------------------------------------------------
# Span row
# ---------------------------------------------------------------------------

def span_to_row(span: Span) -> dict[str, Any]:
    return {
        "trace_id": span.trace_id,
        "span_id": span.id,
        "parent_span_id": span.parent_span_id,
        "name": span.name,
        "kind": span.kind.value,
        "status": span.status.value,
        "status_message": span.status_message,
        "agent_id": span.agent_id,
        "workflow_id": span.workflow_id,
        "start_time": span.start_time,
        "end_time": span.end_time,
        "duration_ms": span.duration_ms,
        "attributes_json": json.dumps(span.attributes),
    }


def row_to_span(row: dict[str, Any]) -> Span:
    return Span(
        id=row["span_id"],
        trace_id=row["trace_id"],
        parent_span_id=row.get("parent_span_id"),
        name=row["name"],
        kind=SpanKind(row["kind"]),
        status=SpanStatus(row["status"]),
        status_message=row.get("status_message"),
        agent_id=row.get("agent_id"),
        workflow_id=row.get("workflow_id"),
        start_time=_parse_dt(row["start_time"]),  # type: ignore[arg-type]
        end_time=_parse_dt(row.get("end_time")),
        attributes=json.loads(row.get("attributes_json") or "{}"),
        events=[],
    )


# ---------------------------------------------------------------------------
# Trace row
# ---------------------------------------------------------------------------

def trace_to_row(trace: Trace) -> dict[str, Any]:
    return {
        "id": trace.id,
        "root_span_id": trace.root_span_id,
        "service_name": trace.metadata.service_name,
        "environment": trace.metadata.environment,
        "created_at": trace.created_at,
        "schema_version": trace.schema_version,
        "metadata_json": json.dumps(trace.metadata.model_dump(mode="json")),
    }


def row_to_trace(trace_row: dict[str, Any], span_rows: list[dict[str, Any]]) -> Trace:
    metadata = TraceMetadata(**json.loads(trace_row.get("metadata_json") or "{}"))
    spans = [row_to_span(r) for r in span_rows]
    return Trace(
        id=trace_row["id"],
        root_span_id=trace_row["root_span_id"],
        spans=spans,
        metadata=metadata,
        created_at=_parse_dt(trace_row["created_at"]),  # type: ignore[arg-type]
        schema_version=trace_row.get("schema_version", "1.0"),
    )


# ---------------------------------------------------------------------------
# Event row
# ---------------------------------------------------------------------------

_EVENT_CLASS_MAP: dict[str, type[BaseEvent]] = {
    EventType.PROMPT.value: PromptEvent,
    EventType.TOOL_CALL.value: ToolCallEvent,
    EventType.MEMORY_READ.value: MemoryEvent,
    EventType.MEMORY_WRITE.value: MemoryEvent,
}


def event_to_row(event: BaseEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "trace_id": event.trace_id,
        "span_id": event.span_id,
        "event_type": event.event_type.value,
        "timestamp": event.timestamp,
        "payload_json": event.model_dump_json(),
    }


def row_to_event(row: dict[str, Any]) -> BaseEvent:
    cls = _EVENT_CLASS_MAP.get(row["event_type"], BaseEvent)
    return cls.model_validate_json(row["payload_json"])

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from replay.core.enums import AgentRole, SpanKind, SpanStatus
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


class SpanEvent(BaseModel):
    """A timestamped annotation attached to a span."""

    name: str
    timestamp: datetime = Field(default_factory=utcnow)
    attributes: dict[str, Any] = Field(default_factory=dict)


class Span(BaseModel):
    """An immutable, finalized span — the atomic unit of tracing."""

    id: str = Field(default_factory=generate_span_id)
    trace_id: str
    parent_span_id: str | None = None
    name: str
    kind: SpanKind = SpanKind.INTERNAL
    start_time: datetime
    end_time: datetime | None = None
    status: SpanStatus = SpanStatus.UNSET
    status_message: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    events: list[SpanEvent] = Field(default_factory=list)
    agent_id: str | None = None
    workflow_id: str | None = None

    model_config = {"frozen": True}

    @property
    def duration_ms(self) -> float | None:
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time).total_seconds() * 1000.0

    def with_status(self, status: SpanStatus, message: str | None = None) -> Span:
        return self.model_copy(update={"status": status, "status_message": message})


class TraceMetadata(BaseModel):
    """Service-level metadata attached to every trace."""

    service_name: str = "unknown"
    service_version: str | None = None
    environment: str | None = None
    host: str | None = None
    tags: dict[str, str] = Field(default_factory=dict)
    agent_id: str | None = None
    agent_role: AgentRole | None = None


class Trace(BaseModel):
    """A complete, self-contained trace — a tree of spans."""

    id: str = Field(default_factory=generate_trace_id)
    root_span_id: str
    spans: list[Span] = Field(default_factory=list)
    metadata: TraceMetadata = Field(default_factory=TraceMetadata)
    created_at: datetime = Field(default_factory=utcnow)
    schema_version: str = "1.0"

    @model_validator(mode="after")
    def _validate_root_span_exists(self) -> Trace:
        if self.spans:
            ids = {s.id for s in self.spans}
            if self.root_span_id not in ids:
                raise ValueError(
                    f"root_span_id {self.root_span_id!r} not found among span IDs"
                )
        return self

    def get_span(self, span_id: str) -> Span | None:
        for span in self.spans:
            if span.id == span_id:
                return span
        return None

    def get_children(self, span_id: str) -> list[Span]:
        return [s for s in self.spans if s.parent_span_id == span_id]

    @property
    def root_span(self) -> Span | None:
        return self.get_span(self.root_span_id)

    @property
    def duration_ms(self) -> float | None:
        root = self.root_span
        return root.duration_ms if root else None

    def span_tree(self) -> dict[str, list[Span]]:
        """Return parent_id → children mapping for tree rendering."""
        tree: dict[str, list[Span]] = {}
        for span in self.spans:
            parent = span.parent_span_id or "__root__"
            tree.setdefault(parent, []).append(span)
        return tree


class TraceEvent(BaseModel):
    """A lightweight atomic event carrying span context."""

    id: str = Field(default_factory=generate_span_id)
    trace_id: str = Field(default_factory=generate_trace_id)
    span_id: str = Field(default_factory=generate_span_id)
    parent_span_id: str | None = None
    name: str
    timestamp: datetime = Field(default_factory=utcnow)
    duration_ms: float | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    status: SpanStatus = SpanStatus.UNSET

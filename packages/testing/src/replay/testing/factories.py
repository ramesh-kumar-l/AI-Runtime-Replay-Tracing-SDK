"""Test data factories for Replay SDK types."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from replay.core.enums import SpanKind, SpanStatus
from replay.core.events import PromptEvent
from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


class SpanFactory:
    """Creates Span instances with sensible defaults for testing."""

    @staticmethod
    def create(
        name: str = "test-span",
        trace_id: str | None = None,
        parent_span_id: str | None = None,
        kind: SpanKind = SpanKind.INTERNAL,
        status: SpanStatus = SpanStatus.OK,
        duration_ms: float = 100.0,
        attributes: dict[str, Any] | None = None,
    ) -> Span:
        start = utcnow()
        end = start + timedelta(milliseconds=duration_ms)
        return Span(
            id=generate_span_id(),
            trace_id=trace_id or generate_trace_id(),
            parent_span_id=parent_span_id,
            name=name,
            kind=kind,
            start_time=start,
            end_time=end,
            status=status,
            attributes=attributes or {},
        )


class TraceFactory:
    """Creates Trace instances with sensible defaults for testing."""

    @staticmethod
    def create(
        service_name: str = "test-service",
        span_count: int = 1,
        root_span_name: str = "root",
    ) -> Trace:
        trace_id = generate_trace_id()
        root = SpanFactory.create(name=root_span_name, trace_id=trace_id)
        spans = [root]
        for i in range(span_count - 1):
            spans.append(
                SpanFactory.create(
                    name=f"child-{i}",
                    trace_id=trace_id,
                    parent_span_id=root.id,
                )
            )
        return Trace(
            id=trace_id,
            root_span_id=root.id,
            spans=spans,
            metadata=TraceMetadata(service_name=service_name),
        )


class PromptEventFactory:
    @staticmethod
    def create(
        trace_id: str | None = None,
        span_id: str | None = None,
        model: str = "gpt-4",
        prompt: str = "Test prompt",
        response: str = "Test response",
    ) -> PromptEvent:
        return PromptEvent(
            trace_id=trace_id or generate_trace_id(),
            span_id=span_id or generate_span_id(),
            model=model,
            prompt=prompt,
            response=response,
        )

"""Convenience accessors for the current trace context."""

from __future__ import annotations

from replay.tracing.span import LiveSpan, get_current_span


def current_span() -> LiveSpan | None:
    """Return the active span in the current async context / thread."""
    return get_current_span()


def current_trace_id() -> str | None:
    """Return the trace ID of the currently active span, if any."""
    span = get_current_span()
    return span.trace_id if span else None


def current_span_id() -> str | None:
    """Return the span ID of the currently active span, if any."""
    span = get_current_span()
    return span.id if span else None


def add_span_attribute(key: str, value: object) -> bool:
    """Add an attribute to the current span. Returns False if no span is active."""
    span = get_current_span()
    if span is None:
        return False
    span.set_attribute(key, value)
    return True


def add_span_event(name: str, attributes: dict[str, object] | None = None) -> bool:
    """Add an event to the current span. Returns False if no span is active."""
    span = get_current_span()
    if span is None:
        return False
    span.add_event(name, attributes)
    return True

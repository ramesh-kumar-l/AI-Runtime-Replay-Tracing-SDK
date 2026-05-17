"""W3C TraceContext propagation (traceparent / tracestate headers)."""

from __future__ import annotations

from typing import Optional

from replay.core.context import SpanContext, TraceContext

_TRACEPARENT_VERSION = "00"


def inject(context: SpanContext, carrier: dict[str, str]) -> None:
    """Inject trace context into an outgoing HTTP header dict."""
    if not context.is_valid:
        return
    carrier["traceparent"] = context.to_traceparent(_TRACEPARENT_VERSION)


def extract(carrier: dict[str, str]) -> Optional[SpanContext]:
    """Extract a SpanContext from an incoming HTTP header dict. Returns None if absent/invalid."""
    traceparent = carrier.get("traceparent") or carrier.get("Traceparent")
    if not traceparent:
        return None
    ctx = SpanContext.from_traceparent(traceparent)
    if ctx is None or not ctx.is_valid:
        return None
    return SpanContext(
        trace_id=ctx.trace_id,
        span_id=ctx.span_id,
        is_remote=True,
        trace_flags=ctx.trace_flags,
    )


def build_trace_context(context: SpanContext) -> TraceContext:
    return TraceContext(
        traceparent=context.to_traceparent() if context.is_valid else None,
    )

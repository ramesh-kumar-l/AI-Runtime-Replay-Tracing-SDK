"""W3C TraceContext + Baggage propagation (traceparent / tracestate / baggage headers)."""

from __future__ import annotations

from replay.core.context import SpanContext, TraceContext
from replay.tracing.baggage import Baggage

_TRACEPARENT_VERSION = "00"


def inject(
    context: SpanContext,
    carrier: dict[str, str],
    baggage: Baggage | None = None,
) -> None:
    """Inject trace context (and optional baggage) into an outgoing header dict."""
    if not context.is_valid:
        return
    carrier["traceparent"] = context.to_traceparent(_TRACEPARENT_VERSION)
    if baggage is not None and not baggage.is_empty:
        baggage.inject(carrier)


def extract(carrier: dict[str, str]) -> tuple[SpanContext | None, Baggage]:
    """Extract SpanContext and Baggage from HTTP headers.

    Returns ``(None, Baggage.empty())`` when traceparent is absent or invalid.
    """
    traceparent = carrier.get("traceparent") or carrier.get("Traceparent")
    extracted_baggage = Baggage.extract(carrier)

    if not traceparent:
        return None, extracted_baggage

    ctx = SpanContext.from_traceparent(traceparent)
    if ctx is None or not ctx.is_valid:
        return None, extracted_baggage

    span_ctx = SpanContext(
        trace_id=ctx.trace_id,
        span_id=ctx.span_id,
        is_remote=True,
        trace_flags=ctx.trace_flags,
    )
    return span_ctx, extracted_baggage


def extract_span_context(carrier: dict[str, str]) -> SpanContext | None:
    """Convenience wrapper — extract only the SpanContext (drops baggage)."""
    span_ctx, _ = extract(carrier)
    return span_ctx


def build_trace_context(
    context: SpanContext,
    baggage: Baggage | None = None,
) -> TraceContext:
    traceparent = context.to_traceparent() if context.is_valid else None
    tracestate: str | None = None
    if baggage is not None and not baggage.is_empty:
        tracestate = baggage.encode()
    return TraceContext(traceparent=traceparent, tracestate=tracestate)

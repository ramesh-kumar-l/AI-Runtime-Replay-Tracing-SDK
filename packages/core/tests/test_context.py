from replay.core.context import SpanContext, TraceContext
from replay.core.utils import generate_span_id, generate_trace_id


def test_span_context_is_valid() -> None:
    ctx = SpanContext(trace_id=generate_trace_id(), span_id=generate_span_id())
    assert ctx.is_valid


def test_span_context_invalid_sentinel() -> None:
    assert not SpanContext.INVALID.is_valid
    assert not SpanContext.INVALID.is_sampled


def test_span_context_is_sampled() -> None:
    sampled = SpanContext(
        trace_id=generate_trace_id(), span_id=generate_span_id(), trace_flags=1
    )
    not_sampled = SpanContext(
        trace_id=generate_trace_id(), span_id=generate_span_id(), trace_flags=0
    )
    assert sampled.is_sampled
    assert not not_sampled.is_sampled


def test_traceparent_roundtrip() -> None:
    trace_id = generate_trace_id()
    span_id = generate_span_id()
    ctx = SpanContext(trace_id=trace_id, span_id=span_id, trace_flags=1)
    header = ctx.to_traceparent()
    assert header.startswith("00-")
    restored = SpanContext.from_traceparent(header)
    assert restored is not None
    assert restored.trace_id == trace_id
    assert restored.span_id == span_id
    assert restored.trace_flags == 1


def test_traceparent_invalid_returns_none() -> None:
    assert SpanContext.from_traceparent("bad") is None
    assert SpanContext.from_traceparent("00-abc-def") is None


def test_trace_context_to_headers() -> None:
    tc = TraceContext(traceparent="00-abc-def-01", tracestate="vendor=value")
    headers = tc.to_headers()
    assert headers["traceparent"] == "00-abc-def-01"
    assert headers["tracestate"] == "vendor=value"


def test_trace_context_from_headers() -> None:
    headers = {"traceparent": "00-abc-def-01"}
    tc = TraceContext.from_headers(headers)
    assert tc.traceparent == "00-abc-def-01"
    assert tc.tracestate is None


def test_trace_context_span_context() -> None:
    trace_id = generate_trace_id()
    span_id = generate_span_id()
    ctx = SpanContext(trace_id=trace_id, span_id=span_id, trace_flags=1)
    tc = TraceContext(traceparent=ctx.to_traceparent())
    recovered = tc.span_context()
    assert recovered is not None
    assert recovered.trace_id == trace_id

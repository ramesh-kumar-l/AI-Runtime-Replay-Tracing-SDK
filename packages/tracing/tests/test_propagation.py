from replay.core.context import SpanContext
from replay.core.utils import generate_span_id, generate_trace_id
from replay.tracing.propagation import extract, inject


def test_inject_adds_traceparent() -> None:
    ctx = SpanContext(
        trace_id=generate_trace_id(), span_id=generate_span_id(), trace_flags=1
    )
    carrier: dict[str, str] = {}
    inject(ctx, carrier)
    assert "traceparent" in carrier
    assert ctx.trace_id in carrier["traceparent"]


def test_inject_invalid_context_skips() -> None:
    carrier: dict[str, str] = {}
    inject(SpanContext.INVALID, carrier)
    assert not carrier


def test_extract_valid_header() -> None:
    trace_id = generate_trace_id()
    span_id = generate_span_id()
    header = f"00-{trace_id}-{span_id}-01"
    ctx = extract({"traceparent": header})
    assert ctx is not None
    assert ctx.trace_id == trace_id
    assert ctx.span_id == span_id
    assert ctx.is_remote


def test_extract_missing_header_returns_none() -> None:
    assert extract({}) is None


def test_extract_malformed_header_returns_none() -> None:
    assert extract({"traceparent": "not-valid"}) is None


def test_roundtrip_inject_extract() -> None:
    original = SpanContext(
        trace_id=generate_trace_id(), span_id=generate_span_id(), trace_flags=1
    )
    carrier: dict[str, str] = {}
    inject(original, carrier)
    recovered = extract(carrier)
    assert recovered is not None
    assert recovered.trace_id == original.trace_id
    assert recovered.span_id == original.span_id

from replay.tracing.baggage import Baggage
from replay.tracing.propagation import extract, inject


def test_baggage_empty() -> None:
    b = Baggage.empty()
    assert b.is_empty
    assert b.agent_id is None


def test_baggage_of() -> None:
    b = Baggage.of(**{"replay-agent-id": "abc123"})
    assert b.agent_id == "abc123"
    assert not b.is_empty


def test_baggage_with_helpers() -> None:
    b = Baggage.empty().with_agent_id("a1").with_workflow_id("w1").with_correlation_id("c1")
    assert b.agent_id == "a1"
    assert b.workflow_id == "w1"
    assert b.correlation_id == "c1"


def test_baggage_set_immutable() -> None:
    b1 = Baggage.empty()
    b2 = b1.set("key", "val")
    assert b1.is_empty
    assert b2.get("key") == "val"


def test_baggage_remove() -> None:
    b = Baggage.of(**{"k": "v", "k2": "v2"})
    b2 = b.remove("k")
    assert b2.get("k") is None
    assert b2.get("k2") == "v2"


def test_baggage_encode_parse_roundtrip() -> None:
    b = (
        Baggage.empty()
        .with_agent_id("agent-xyz")
        .with_workflow_id("wf-123")
    )
    encoded = b.encode()
    parsed = Baggage.parse(encoded)
    assert parsed.agent_id == "agent-xyz"
    assert parsed.workflow_id == "wf-123"


def test_baggage_inject_extract_carrier() -> None:
    b = Baggage.empty().with_agent_id("agt").with_workflow_id("wfl")
    carrier: dict[str, str] = {}
    b.inject(carrier)
    assert "baggage" in carrier

    extracted = Baggage.extract(carrier)
    assert extracted.agent_id == "agt"
    assert extracted.workflow_id == "wfl"


def test_baggage_case_insensitive_extract() -> None:
    carrier = {"Baggage": "replay-agent-id=agt1"}
    b = Baggage.extract(carrier)
    assert b.agent_id == "agt1"


def test_propagation_inject_with_baggage() -> None:
    from replay.core.context import SpanContext

    ctx = SpanContext(trace_id="a" * 32, span_id="b" * 16)
    baggage = Baggage.empty().with_agent_id("my-agent")
    carrier: dict[str, str] = {}
    inject(ctx, carrier, baggage)

    assert "traceparent" in carrier
    assert "baggage" in carrier
    assert "replay-agent-id=my-agent" in carrier["baggage"]


def test_propagation_extract_both() -> None:
    from replay.core.context import SpanContext

    ctx = SpanContext(trace_id="a" * 32, span_id="b" * 16)
    baggage = Baggage.empty().with_workflow_id("wf999")
    carrier: dict[str, str] = {}
    inject(ctx, carrier, baggage)

    extracted_ctx, extracted_baggage = extract(carrier)
    assert extracted_ctx is not None
    assert extracted_ctx.trace_id == "a" * 32
    assert extracted_baggage.workflow_id == "wf999"


def test_propagation_extract_no_baggage() -> None:
    from replay.core.context import SpanContext

    ctx = SpanContext(trace_id="c" * 32, span_id="d" * 16)
    carrier: dict[str, str] = {}
    inject(ctx, carrier)

    extracted_ctx, extracted_baggage = extract(carrier)
    assert extracted_ctx is not None
    assert extracted_baggage.is_empty


def test_propagation_missing_traceparent() -> None:
    extracted_ctx, extracted_baggage = extract({})
    assert extracted_ctx is None
    assert extracted_baggage.is_empty


def test_baggage_url_encoding() -> None:
    b = Baggage.empty().set("key", "value with spaces")
    encoded = b.encode()
    parsed = Baggage.parse(encoded)
    assert parsed.get("key") == "value with spaces"

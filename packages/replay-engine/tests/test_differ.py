from replay.core.enums import DiffKind
from replay.core.models import Span, Trace
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.replay_engine.differ import ReplayDiffer


def _make_trace(*span_names: str) -> Trace:
    trace_id = generate_trace_id()
    spans = []
    for name in span_names:
        spans.append(
            Span(
                id=generate_span_id(),
                trace_id=trace_id,
                name=name,
                start_time=utcnow(),
                end_time=utcnow(),
            )
        )
    return Trace(id=trace_id, root_span_id=spans[0].id, spans=spans)


def test_identical_traces_no_diffs() -> None:
    orig = _make_trace("root", "child")
    differ = ReplayDiffer()
    diffs = differ.diff(orig, orig)
    assert diffs == []


def test_added_span_detected() -> None:
    orig = _make_trace("root")
    repl = _make_trace("root", "extra")
    differ = ReplayDiffer()
    diffs = differ.diff(orig, repl)
    assert any(d.kind == DiffKind.ADDED and d.span_name == "extra" for d in diffs)


def test_removed_span_detected() -> None:
    orig = _make_trace("root", "child")
    repl = _make_trace("root")
    differ = ReplayDiffer()
    diffs = differ.diff(orig, repl)
    assert any(d.kind == DiffKind.REMOVED and d.span_name == "child" for d in diffs)


def test_modified_attribute_detected() -> None:
    trace_id = generate_trace_id()
    span_orig = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="op",
        start_time=utcnow(),
        end_time=utcnow(),
        attributes={"k": "orig"},
    )
    span_repl = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="op",
        start_time=utcnow(),
        end_time=utcnow(),
        attributes={"k": "changed"},
    )
    orig = Trace(id=trace_id, root_span_id=span_orig.id, spans=[span_orig])
    repl = Trace(id=trace_id, root_span_id=span_repl.id, spans=[span_repl])
    diffs = ReplayDiffer().diff(orig, repl)
    assert any(d.kind == DiffKind.MODIFIED and d.field == "attributes.k" for d in diffs)

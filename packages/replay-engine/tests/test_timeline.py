from datetime import timedelta

from replay.core.models import Span, Trace
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.replay_engine.timeline import ReplayTimeline


def test_timeline_sorted_by_start_time() -> None:
    trace_id = generate_trace_id()
    t = utcnow()
    s1 = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="late",
        start_time=t + timedelta(seconds=1),
        end_time=t + timedelta(seconds=2),
    )
    s2 = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="early",
        start_time=t,
        end_time=t + timedelta(milliseconds=500),
    )
    trace = Trace(id=trace_id, root_span_id=s2.id, spans=[s1, s2])
    timeline = ReplayTimeline(trace)
    steps = timeline.steps()
    assert steps[0].span.name == "early"
    assert steps[1].span.name == "late"


def test_timeline_depth_calculation() -> None:
    trace_id = generate_trace_id()
    t = utcnow()
    root = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="root",
        start_time=t,
        end_time=t + timedelta(seconds=1),
    )
    child = Span(
        id=generate_span_id(),
        trace_id=trace_id,
        name="child",
        parent_span_id=root.id,
        start_time=t + timedelta(milliseconds=10),
        end_time=t + timedelta(milliseconds=500),
    )
    trace = Trace(id=trace_id, root_span_id=root.id, spans=[root, child])
    timeline = ReplayTimeline(trace)
    steps_by_name = {s.span.name: s for s in timeline.steps()}
    assert steps_by_name["root"].depth == 0
    assert steps_by_name["child"].depth == 1


def test_timeline_max_steps() -> None:
    trace_id = generate_trace_id()
    t = utcnow()
    spans = [
        Span(
            id=generate_span_id(),
            trace_id=trace_id,
            name=f"s{i}",
            start_time=t + timedelta(milliseconds=i * 10),
            end_time=t + timedelta(milliseconds=i * 10 + 5),
        )
        for i in range(5)
    ]
    trace = Trace(id=trace_id, root_span_id=spans[0].id, spans=spans)
    timeline = ReplayTimeline(trace)
    assert len(timeline.steps(max_steps=3)) == 3

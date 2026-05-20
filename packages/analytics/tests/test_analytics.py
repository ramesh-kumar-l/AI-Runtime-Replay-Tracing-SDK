from datetime import timedelta

import pytest

from replay.core.enums import SpanStatus
from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.analytics.aggregator import TraceAggregator
from replay.analytics.failure import FailureAnalyzer
from replay.analytics.models import TimeRange
from replay.analytics.service import AnalyticsService


def make_span(
    trace_id: str,
    name: str = "root",
    status: SpanStatus = SpanStatus.OK,
    duration_ms: float = 100.0,
    error_msg: str | None = None,
    agent_id: str | None = None,
) -> Span:
    start = utcnow()
    return Span(
        trace_id=trace_id,
        name=name,
        status=status,
        status_message=error_msg,
        start_time=start,
        end_time=start + timedelta(milliseconds=duration_ms),
        agent_id=agent_id,
    )


def make_trace(
    name: str = "root",
    status: SpanStatus = SpanStatus.OK,
    duration_ms: float = 100.0,
    service: str = "svc",
) -> Trace:
    tid = generate_trace_id()
    span = make_span(tid, name=name, status=status, duration_ms=duration_ms)
    return Trace(
        id=tid,
        root_span_id=span.id,
        spans=[span],
        metadata=TraceMetadata(service_name=service),
    )


# ---------------------------------------------------------------------------
# TraceAggregator
# ---------------------------------------------------------------------------

def test_aggregator_count() -> None:
    traces = [make_trace(duration_ms=100.0) for _ in range(5)]
    agg = TraceAggregator()
    result = agg.aggregate(traces)
    assert result["root"].count == 5


def test_aggregator_error_rate() -> None:
    ok_traces = [make_trace(status=SpanStatus.OK) for _ in range(8)]
    err_traces = [make_trace(status=SpanStatus.ERROR) for _ in range(2)]
    agg = TraceAggregator()
    result = agg.aggregate(ok_traces + err_traces)
    metrics = result["root"]
    assert metrics.error_count == 2
    assert metrics.error_rate == pytest.approx(0.2)


def test_aggregator_percentiles() -> None:
    # 10 spans with durations 10, 20, ..., 100 ms
    traces = [make_trace(duration_ms=float(i * 10)) for i in range(1, 11)]
    agg = TraceAggregator()
    result = agg.aggregate(traces)
    metrics = result["root"]
    assert metrics.p50_ms == pytest.approx(55.0, abs=5.0)
    assert metrics.p95_ms == pytest.approx(95.0, abs=5.0)


def test_aggregator_by_agent() -> None:
    tid = generate_trace_id()
    agent_a = generate_span_id()
    agent_b = generate_span_id()
    spans = [
        make_span(tid, agent_id=agent_a, duration_ms=100.0),
        make_span(tid, agent_id=agent_a, duration_ms=200.0),
        make_span(tid, agent_id=agent_b, duration_ms=50.0),
    ]
    # Build a trace with 3 spans (multi-span trace)
    root = spans[0]
    trace = Trace(id=tid, root_span_id=root.id, spans=spans)
    agg = TraceAggregator()
    result = agg.aggregate_by_agent([trace])
    assert agent_a in result
    assert agent_b in result
    assert result[agent_a].count == 2


# ---------------------------------------------------------------------------
# FailureAnalyzer
# ---------------------------------------------------------------------------

def test_failure_analyzer_no_errors() -> None:
    traces = [make_trace(status=SpanStatus.OK) for _ in range(5)]
    analyzer = FailureAnalyzer()
    patterns = analyzer.analyze(traces)
    assert patterns == []


def test_failure_analyzer_groups_by_message() -> None:
    traces = [
        make_trace(status=SpanStatus.ERROR, name="call-llm"),
        make_trace(status=SpanStatus.ERROR, name="call-llm"),
        make_trace(status=SpanStatus.ERROR, name="call-llm"),
    ]
    analyzer = FailureAnalyzer()
    patterns = analyzer.analyze(traces)
    assert len(patterns) == 1
    assert patterns[0].occurrence_count == 3
    assert "call-llm" in patterns[0].affected_span_names


def test_failure_analyzer_distinct_messages() -> None:
    t1 = make_trace(status=SpanStatus.ERROR, name="span-a")
    t2 = make_trace(status=SpanStatus.ERROR, name="span-b")
    # Different names → different patterns
    analyzer = FailureAnalyzer()
    patterns = analyzer.analyze([t1, t2])
    assert len(patterns) == 2


def test_failure_analyzer_sorted_by_count() -> None:
    errors_a = [make_trace(status=SpanStatus.ERROR, name="a") for _ in range(3)]
    errors_b = [make_trace(status=SpanStatus.ERROR, name="b") for _ in range(5)]
    analyzer = FailureAnalyzer()
    patterns = analyzer.analyze(errors_a + errors_b)
    assert patterns[0].occurrence_count >= patterns[1].occurrence_count


# ---------------------------------------------------------------------------
# AnalyticsService (against SQLiteBackend)
# ---------------------------------------------------------------------------

async def test_analytics_service_report(backend) -> None:
    svc = AnalyticsService(backend)
    now = utcnow()
    trace = make_trace()
    await backend.save_trace(trace)

    time_range = TimeRange(
        start=now - timedelta(minutes=5),
        end=now + timedelta(minutes=5),
    )
    report = await svc.report(time_range)
    assert report.total_traces == 1
    assert "root" in report.metrics_by_span


async def test_analytics_service_span_metrics(backend) -> None:
    svc = AnalyticsService(backend)
    now = utcnow()
    for _ in range(3):
        await backend.save_trace(make_trace(duration_ms=100.0))

    time_range = TimeRange(
        start=now - timedelta(minutes=1),
        end=now + timedelta(minutes=5),
    )
    metrics = await svc.span_metrics("root", time_range)
    assert metrics is not None
    assert metrics.count == 3


async def test_analytics_service_failure_report(backend) -> None:
    svc = AnalyticsService(backend)
    now = utcnow()
    for _ in range(3):
        await backend.save_trace(make_trace(status=SpanStatus.ERROR))

    time_range = TimeRange(
        start=now - timedelta(minutes=1),
        end=now + timedelta(minutes=5),
    )
    patterns = await svc.failure_report(time_range)
    assert len(patterns) >= 1
    assert patterns[0].occurrence_count >= 3


async def test_analytics_empty_range(backend) -> None:
    svc = AnalyticsService(backend)
    now = utcnow()
    time_range = TimeRange(
        start=now - timedelta(days=2),
        end=now - timedelta(days=1),
    )
    report = await svc.report(time_range)
    assert report.total_traces == 0

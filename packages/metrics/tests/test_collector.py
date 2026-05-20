from datetime import timedelta

import pytest
from prometheus_client import CollectorRegistry

from replay.core.enums import SpanKind, SpanStatus
from replay.core.models import Span
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.metrics.collector import MetricsCollector
from replay.tracing.span import LiveSpan


def make_finished_span(
    name: str = "test-op",
    status: SpanStatus = SpanStatus.OK,
    duration_ms: float = 100.0,
    token_count: int = 0,
    model: str | None = None,
) -> Span:
    start = utcnow()
    attrs = {}
    if token_count:
        attrs["token_count"] = token_count
    if model:
        attrs["model"] = model
    return Span(
        trace_id=generate_trace_id(),
        name=name,
        kind=SpanKind.INTERNAL,
        status=status,
        start_time=start,
        end_time=start + timedelta(milliseconds=duration_ms),
        attributes=attrs,
    )


@pytest.fixture
def registry() -> CollectorRegistry:
    return CollectorRegistry()


@pytest.fixture
def collector(registry: CollectorRegistry) -> MetricsCollector:
    return MetricsCollector(registry=registry, service_name="test-svc")


def test_collector_counts_spans(collector: MetricsCollector, registry: CollectorRegistry) -> None:
    span = make_finished_span()
    collector.on_end(span)
    samples = {
        s.name: s.value
        for m in registry.collect()
        for s in m.samples
        if m.name == "replay_spans_total"
    }
    assert any(v >= 1 for v in samples.values())


def test_collector_records_duration(collector: MetricsCollector, registry: CollectorRegistry) -> None:
    span = make_finished_span(duration_ms=250.0)
    collector.on_end(span)
    names = {m.name for m in registry.collect()}
    assert "replay_span_duration_ms" in names


def test_collector_counts_errors(collector: MetricsCollector, registry: CollectorRegistry) -> None:
    span = make_finished_span(status=SpanStatus.ERROR)
    collector.on_end(span)
    error_samples = [
        s.value
        for m in registry.collect()
        for s in m.samples
        if m.name == "replay_errors_total"
    ]
    assert any(v >= 1 for v in error_samples)


def test_collector_tracks_active_spans(collector: MetricsCollector, registry: CollectorRegistry) -> None:
    live = LiveSpan(name="active", trace_id=generate_trace_id())
    collector.on_start(live)
    active_samples = [
        s.value
        for m in registry.collect()
        for s in m.samples
        if m.name == "replay_active_spans"
    ]
    assert any(v >= 1 for v in active_samples)
    finished = live._to_immutable()
    collector.on_end(finished)
    active_samples_after = [
        s.value
        for m in registry.collect()
        for s in m.samples
        if m.name == "replay_active_spans"
    ]
    assert all(v == 0 for v in active_samples_after)


def test_collector_records_tokens(collector: MetricsCollector, registry: CollectorRegistry) -> None:
    span = make_finished_span(token_count=500, model="gpt-4o")
    collector.on_end(span)
    token_samples = [
        s.value
        for m in registry.collect()
        for s in m.samples
        if m.name == "replay_tokens_total_total"
    ]
    assert any(v >= 500 for v in token_samples)


async def test_collector_force_flush(collector: MetricsCollector) -> None:
    result = await collector.force_flush()
    assert result is True


async def test_collector_shutdown(collector: MetricsCollector) -> None:
    await collector.shutdown()  # no exception

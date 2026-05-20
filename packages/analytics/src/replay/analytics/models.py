"""Analytics data models — metrics, reports, time ranges."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class TimeRange:
    start: datetime
    end: datetime

    def contains(self, dt: datetime) -> bool:
        return self.start <= dt <= self.end

    @property
    def duration_seconds(self) -> float:
        return (self.end - self.start).total_seconds()


@dataclass(frozen=True)
class SpanMetrics:
    count: int
    error_count: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    total_tokens: int = 0

    @property
    def error_rate(self) -> float:
        if self.count == 0:
            return 0.0
        return self.error_count / self.count


@dataclass(frozen=True)
class FailurePattern:
    pattern_id: str
    description: str
    affected_span_names: list[str]
    occurrence_count: int
    first_seen: datetime
    last_seen: datetime
    sample_trace_ids: list[str]


@dataclass(frozen=True)
class AnalyticsReport:
    time_range: TimeRange
    total_traces: int
    metrics_by_span: dict[str, SpanMetrics]
    failure_patterns: list[FailurePattern]
    top_errors: list[tuple[str, int]]
    token_usage_summary: dict[str, int]
    agent_metrics: dict[str, SpanMetrics]

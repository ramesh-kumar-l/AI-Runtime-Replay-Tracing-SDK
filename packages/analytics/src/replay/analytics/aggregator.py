"""TraceAggregator — compute SpanMetrics from lists of Trace objects."""

from __future__ import annotations

from collections import defaultdict

from replay.core.enums import SpanStatus
from replay.core.models import Span, Trace
from replay.analytics.models import SpanMetrics


class TraceAggregator:
    """Aggregates span-level metrics across a batch of traces."""

    def aggregate(self, traces: list[Trace]) -> dict[str, SpanMetrics]:
        """Group spans by name and compute metrics for each group."""
        buckets: dict[str, list[Span]] = defaultdict(list)
        for trace in traces:
            for span in trace.spans:
                buckets[span.name].append(span)
        return {name: self._metrics_for(spans) for name, spans in buckets.items()}

    def aggregate_by_agent(self, traces: list[Trace]) -> dict[str, SpanMetrics]:
        """Group spans by agent_id and compute metrics per agent."""
        buckets: dict[str, list[Span]] = defaultdict(list)
        for trace in traces:
            for span in trace.spans:
                if span.agent_id:
                    buckets[span.agent_id].append(span)
        return {agent_id: self._metrics_for(spans) for agent_id, spans in buckets.items()}

    def _metrics_for(self, spans: list[Span]) -> SpanMetrics:
        durations = [s.duration_ms for s in spans if s.duration_ms is not None]
        error_count = sum(1 for s in spans if s.status == SpanStatus.ERROR)
        total_tokens = sum(
            int(s.attributes.get("llm.token_count.total", 0))
            + int(s.attributes.get("token_count", 0))
            for s in spans
        )

        if not durations:
            return SpanMetrics(
                count=len(spans),
                error_count=error_count,
                p50_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                mean_ms=0.0,
                total_tokens=total_tokens,
            )

        sorted_d = sorted(durations)
        return SpanMetrics(
            count=len(spans),
            error_count=error_count,
            p50_ms=self._percentile(sorted_d, 50),
            p95_ms=self._percentile(sorted_d, 95),
            p99_ms=self._percentile(sorted_d, 99),
            mean_ms=sum(sorted_d) / len(sorted_d),
            total_tokens=total_tokens,
        )

    @staticmethod
    def _percentile(sorted_values: list[float], p: float) -> float:
        if not sorted_values:
            return 0.0
        k = (len(sorted_values) - 1) * p / 100.0
        low = int(k)
        high = min(low + 1, len(sorted_values) - 1)
        frac = k - low
        return sorted_values[low] + frac * (sorted_values[high] - sorted_values[low])

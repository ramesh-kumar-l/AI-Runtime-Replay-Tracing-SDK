"""AnalyticsService — high-level analytics queries over stored traces."""

from __future__ import annotations

from collections import Counter

from replay.storage.base import StorageBackend
from replay.analytics.aggregator import TraceAggregator
from replay.analytics.failure import FailureAnalyzer
from replay.analytics.models import (
    AnalyticsReport,
    FailurePattern,
    SpanMetrics,
    TimeRange,
)


class AnalyticsService:
    """Queries stored traces and produces analytics reports.

    All query methods fetch traces from the storage backend and compute results
    in-process. For high-volume deployments, pair with the ClickHouse backend
    which supports push-down aggregation queries.
    """

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._aggregator = TraceAggregator()
        self._failure_analyzer = FailureAnalyzer()

    async def report(
        self,
        time_range: TimeRange,
        service_name: str | None = None,
        limit: int = 1000,
    ) -> AnalyticsReport:
        """Generate a full analytics report for a time window."""
        traces = await self._backend.list_traces(
            limit=limit,
            offset=0,
            service_name=service_name,
        )
        in_range = [
            t for t in traces if time_range.contains(t.created_at)
        ]

        metrics_by_span = self._aggregator.aggregate(in_range)
        agent_metrics = self._aggregator.aggregate_by_agent(in_range)
        failure_patterns = self._failure_analyzer.analyze(in_range)

        # Top errors from failure patterns
        top_errors: list[tuple[str, int]] = [
            (fp.description, fp.occurrence_count)
            for fp in sorted(failure_patterns, key=lambda p: p.occurrence_count, reverse=True)[:10]
        ]

        # Token usage per model from span attributes
        token_counter: Counter[str] = Counter()
        for trace in in_range:
            for span in trace.spans:
                model = span.attributes.get("llm.model") or span.attributes.get("model")
                tokens = int(
                    span.attributes.get("llm.token_count.total", 0)
                    or span.attributes.get("token_count", 0)
                )
                if model and tokens:
                    token_counter[str(model)] += tokens

        return AnalyticsReport(
            time_range=time_range,
            total_traces=len(in_range),
            metrics_by_span=metrics_by_span,
            failure_patterns=failure_patterns,
            top_errors=top_errors,
            token_usage_summary=dict(token_counter),
            agent_metrics=agent_metrics,
        )

    async def span_metrics(
        self,
        span_name: str,
        time_range: TimeRange,
        limit: int = 1000,
    ) -> SpanMetrics | None:
        """Metrics for a single span name."""
        report = await self.report(time_range, limit=limit)
        return report.metrics_by_span.get(span_name)

    async def failure_report(
        self,
        time_range: TimeRange,
        limit: int = 1000,
    ) -> list[FailurePattern]:
        """Return failure patterns without computing the full report."""
        traces = await self._backend.list_traces(limit=limit)
        in_range = [t for t in traces if time_range.contains(t.created_at)]
        return self._failure_analyzer.analyze(in_range)

    async def token_usage(
        self,
        time_range: TimeRange,
        limit: int = 1000,
    ) -> dict[str, int]:
        """Token usage aggregated per model within the time range."""
        report = await self.report(time_range, limit=limit)
        return report.token_usage_summary

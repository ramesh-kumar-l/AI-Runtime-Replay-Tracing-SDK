"""MetricsCollector — SpanProcessor that records Prometheus metrics for every span."""

from __future__ import annotations

from typing import Any

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    REGISTRY,
)

from replay.core.enums import SpanStatus
from replay.core.models import Span
from replay.tracing.processor import SpanProcessor
from replay.tracing.span import LiveSpan

_DEFAULT_DURATION_BUCKETS = (
    10.0, 50.0, 100.0, 250.0, 500.0, 1000.0, 2500.0, 5000.0, float("inf")
)


class MetricsCollector(SpanProcessor):
    """Records per-span Prometheus metrics.

    Plugs into the span processor pipeline.  Place it before the batch processor
    so metrics are recorded synchronously on each span end:

    .. code-block:: python

        collector = MetricsCollector()
        tracer.add_processor(collector)
        tracer.add_processor(BatchSpanProcessor(StorageExporter(backend)))

    Metrics emitted:

    * ``replay_spans_total`` — Counter, labels: service, span_name, status, kind
    * ``replay_span_duration_ms`` — Histogram, labels: service, span_name
    * ``replay_tokens_total`` — Counter, labels: service, model, provider
    * ``replay_errors_total`` — Counter, labels: service, span_name, error_type
    * ``replay_active_spans`` — Gauge, labels: service
    """

    def __init__(
        self,
        registry: CollectorRegistry | None = None,
        service_name: str = "unknown",
    ) -> None:
        self.registry = registry or REGISTRY
        self.service_name = service_name
        self._setup_metrics()

    def _setup_metrics(self) -> None:
        reg = self.registry
        self._spans_total = Counter(
            "replay_spans_total",
            "Total number of spans completed",
            ["service", "span_name", "status", "kind"],
            registry=reg,
        )
        self._duration_ms = Histogram(
            "replay_span_duration_ms",
            "Span duration in milliseconds",
            ["service", "span_name"],
            buckets=_DEFAULT_DURATION_BUCKETS,
            registry=reg,
        )
        self._tokens_total = Counter(
            "replay_tokens_total",
            "Total LLM tokens processed",
            ["service", "model", "provider"],
            registry=reg,
        )
        self._errors_total = Counter(
            "replay_errors_total",
            "Total error spans",
            ["service", "span_name", "error_type"],
            registry=reg,
        )
        self._active_spans = Gauge(
            "replay_active_spans",
            "Currently open (in-flight) spans",
            ["service"],
            registry=reg,
        )

    # ------------------------------------------------------------------
    # SpanProcessor interface
    # ------------------------------------------------------------------

    def on_start(self, span: LiveSpan) -> None:
        self._active_spans.labels(service=self.service_name).inc()

    def on_end(self, span: Span) -> None:
        self._active_spans.labels(service=self.service_name).dec()

        labels_base = dict(
            service=self.service_name,
            span_name=span.name,
            status=span.status,
            kind=span.kind,
        )
        self._spans_total.labels(**labels_base).inc()

        if span.duration_ms is not None:
            self._duration_ms.labels(
                service=self.service_name,
                span_name=span.name,
            ).observe(span.duration_ms)

        if span.status == SpanStatus.ERROR:
            error_type = (span.status_message or "unknown").split(":")[0][:64]
            self._errors_total.labels(
                service=self.service_name,
                span_name=span.name,
                error_type=error_type,
            ).inc()

        # Token metrics from LLM span attributes
        model = str(
            span.attributes.get("llm.model")
            or span.attributes.get("model")
            or "unknown"
        )
        provider = str(span.attributes.get("llm.provider") or span.attributes.get("provider") or "unknown")
        tokens = int(
            span.attributes.get("llm.token_count.total", 0)
            or span.attributes.get("token_count", 0)
        )
        if tokens > 0:
            self._tokens_total.labels(
                service=self.service_name,
                model=model,
                provider=provider,
            ).inc(tokens)

    async def force_flush(self, timeout_ms: int = 5000) -> bool:  # noqa: B027
        return True

    async def shutdown(self) -> None:  # noqa: B027
        pass

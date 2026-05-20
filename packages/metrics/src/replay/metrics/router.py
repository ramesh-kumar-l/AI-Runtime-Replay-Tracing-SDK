"""FastAPI router for the Prometheus /metrics endpoint."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, generate_latest

try:
    from fastapi import APIRouter
    from fastapi.responses import PlainTextResponse
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "fastapi is required for replay.metrics.router. "
        "Install it with: pip install replay-metrics[fastapi]"
    ) from exc

from replay.metrics.collector import MetricsCollector


def create_metrics_router(collector: MetricsCollector) -> APIRouter:
    """Return a FastAPI router that serves Prometheus metrics at GET /metrics."""
    router = APIRouter(tags=["observability"])

    @router.get(
        "/metrics",
        response_class=PlainTextResponse,
        summary="Prometheus metrics",
        description="Exposes Prometheus-compatible metrics for scraping.",
    )
    async def metrics_endpoint() -> str:
        return generate_latest(collector.registry).decode("utf-8")

    return router

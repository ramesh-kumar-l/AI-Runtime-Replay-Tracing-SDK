"""Trace-aware HTTP client — automatically injects traceparent + baggage headers."""

from __future__ import annotations

from typing import Any

try:
    import httpx
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "httpx is required for TraceAwareHTTPClient. "
        "Install it with: pip install httpx"
    ) from exc

from replay.tracing.baggage import Baggage
from replay.tracing.propagation import inject
from replay.tracing.span import get_current_span


class TraceAwareHTTPClient:
    """Async HTTP client that propagates the active trace context on every request.

    Usage::

        client = TraceAwareHTTPClient(base_url="http://agent-b:8080")
        async with client:
            resp = await client.get("/invoke", baggage=baggage)

    The ``traceparent`` header is injected automatically from the active span.
    Pass ``baggage`` to also inject ``replay-agent-id``, ``replay-workflow-id``, etc.
    """

    def __init__(
        self,
        *,
        base_url: str = "",
        timeout: float = 30.0,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> None:
        self._default_baggage = baggage or Baggage.empty()
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers=headers or {},
            **kwargs,
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def __aenter__(self) -> TraceAwareHTTPClient:
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self._client.__aexit__(*args)

    async def aclose(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------
    # Propagation
    # ------------------------------------------------------------------

    def _build_headers(
        self,
        extra_headers: dict[str, str] | None,
        baggage: Baggage | None,
    ) -> dict[str, str]:
        carrier: dict[str, str] = {}
        span = get_current_span()
        if span is not None:
            from replay.core.context import SpanContext

            ctx = SpanContext(trace_id=span.trace_id, span_id=span.id)
            effective_baggage = baggage or self._default_baggage
            inject(ctx, carrier, effective_baggage if not effective_baggage.is_empty else None)
        if extra_headers:
            carrier.update(extra_headers)
        return carrier

    # ------------------------------------------------------------------
    # HTTP verbs
    # ------------------------------------------------------------------

    async def get(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.get(url, headers=merged, **kwargs)

    async def post(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.post(url, headers=merged, **kwargs)

    async def put(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.put(url, headers=merged, **kwargs)

    async def delete(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.delete(url, headers=merged, **kwargs)

    async def patch(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.patch(url, headers=merged, **kwargs)

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        baggage: Baggage | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        merged = self._build_headers(headers, baggage)
        return await self._client.request(method, url, headers=merged, **kwargs)

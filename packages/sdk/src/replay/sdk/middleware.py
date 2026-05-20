"""ASGI middleware for automatic HTTP request tracing."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from replay.core.enums import SpanKind, SpanStatus
from replay.sdk.client import get_client
from replay.tracing.propagation import extract

_ASGIScope = dict[str, Any]
_ASGIReceive = Callable[[], Awaitable[dict[str, Any]]]
_ASGISend = Callable[[dict[str, Any]], Awaitable[None]]
_ASGIApp = Callable[[_ASGIScope, _ASGIReceive, _ASGISend], Awaitable[None]]


class TraceMiddleware:
    """ASGI middleware that creates a root span for each incoming HTTP request.

    Propagates W3C ``traceparent`` and ``baggage`` headers from upstream callers.
    Baggage entries ``replay-agent-id`` and ``replay-workflow-id`` are automatically
    recorded as span attributes when present.

    Usage with FastAPI::

        from fastapi import FastAPI
        from replay.sdk.middleware import TraceMiddleware

        app = FastAPI()
        app.add_middleware(TraceMiddleware)
    """

    def __init__(self, app: _ASGIApp) -> None:
        self._app = app

    async def __call__(
        self,
        scope: _ASGIScope,
        receive: _ASGIReceive,
        send: _ASGISend,
    ) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        client = get_client()
        if client is None or not client.config.enabled or client._tracer is None:
            await self._app(scope, receive, send)
            return

        # Extract W3C traceparent + baggage from incoming headers
        headers = dict(scope.get("headers", []))
        carrier = {k.decode(): v.decode() for k, v in headers.items()}
        remote_ctx, baggage = extract(carrier)

        method = scope.get("method", "GET")
        path = scope.get("path", "/")
        span_name = f"{method} {path}"

        attrs: dict[str, Any] = {
            "http.method": method,
            "http.path": path,
            "http.scheme": scope.get("scheme", "http"),
        }

        # Promote baggage agent/workflow IDs to span attributes
        if baggage.agent_id:
            attrs["replay.agent_id"] = baggage.agent_id
        if baggage.workflow_id:
            attrs["replay.workflow_id"] = baggage.workflow_id
        if baggage.correlation_id:
            attrs["replay.correlation_id"] = baggage.correlation_id

        async with client.tracer.start_span_async(
            span_name,
            kind=SpanKind.SERVER,
            attributes=attrs,
        ) as span:
            if remote_ctx:
                span.set_attribute("http.remote_trace_id", remote_ctx.trace_id)

            status_code = 200

            async def send_with_capture(message: dict[str, Any]) -> None:
                nonlocal status_code
                if message["type"] == "http.response.start":
                    status_code = message.get("status", 200)
                await send(message)

            try:
                await self._app(scope, receive, send_with_capture)
                span.set_attribute("http.status_code", status_code)
                if status_code >= 400:
                    span.set_status(SpanStatus.ERROR, f"HTTP {status_code}")
                else:
                    span.set_status(SpanStatus.OK)
            except Exception as exc:
                span.record_exception(exc)
                raise

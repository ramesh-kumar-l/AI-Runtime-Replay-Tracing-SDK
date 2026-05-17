"""Helpers for tracing tool / function calls in agent systems."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from replay.core.enums import SpanKind, SpanStatus
from replay.core.events import ToolCallEvent
from replay.core.utils import utcnow
from replay.sdk.client import ReplayClient, get_client


@asynccontextmanager
async def trace_tool(
    tool_name: str,
    tool_input: dict[str, Any] | None = None,
    *,
    client: ReplayClient | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    """Async context manager that records a ToolCallEvent.

    Usage::

        async with trace_tool("web_search", {"query": "..."}) as ctx:
            result = await search(query)
            ctx["output"] = result
    """
    _client = client or get_client()
    ctx: dict[str, Any] = {}
    start = utcnow()

    if _client is None or not _client.config.enabled or _client._tracer is None:
        yield ctx
        return

    async with _client.tracer.start_span_async(
        f"tool.{tool_name}",
        kind=SpanKind.INTERNAL,
        attributes={"tool.name": tool_name},
    ) as span:
        try:
            yield ctx
            span.set_status(SpanStatus.OK)
            success = True
            error_msg: str | None = None
        except Exception as exc:
            span.record_exception(exc)
            success = False
            error_msg = str(exc)
            raise
        finally:
            end = utcnow()
            latency = (end - start).total_seconds() * 1000.0
            evt = ToolCallEvent(
                trace_id=span.trace_id,
                span_id=span.id,
                tool_name=tool_name,
                tool_input=tool_input or {},
                tool_output=ctx.get("output"),
                success=success,
                error_message=error_msg,
                duration_ms=latency,
            )
            await _client.backend.save_event(evt)
            span.set_attribute("tool.duration_ms", latency)
            span.set_attribute("tool.success", success)

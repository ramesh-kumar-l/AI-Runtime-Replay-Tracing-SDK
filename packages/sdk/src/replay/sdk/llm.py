"""Helpers for tracing LLM prompt/response calls."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from replay.core.enums import SpanKind, SpanStatus
from replay.core.events import PromptEvent, TokenUsage
from replay.core.utils import utcnow
from replay.sdk.client import ReplayClient, get_client


@asynccontextmanager
async def trace_prompt(
    model: str,
    prompt: str,
    *,
    provider: str | None = None,
    system_prompt: str | None = None,
    client: ReplayClient | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    """Async context manager that records a PromptEvent for an LLM call.

    Usage::

        async with trace_prompt("gpt-4", user_message) as ctx:
            response = await openai_client.chat.completions.create(...)
            ctx["response"] = response.choices[0].message.content
            ctx["token_usage"] = {"prompt_tokens": 10, "total_tokens": 15}
    """
    _client = client or get_client()
    ctx: dict[str, Any] = {}
    start = utcnow()

    if _client is None or not _client.config.enabled or _client._tracer is None:
        yield ctx
        return

    async with _client.tracer.start_span_async(
        f"llm.{model}",
        kind=SpanKind.CLIENT,
        attributes={"llm.model": model, "llm.provider": provider or "unknown"},
    ) as span:
        span.set_attribute("llm.prompt_length", len(prompt))
        try:
            yield ctx
            span.set_status(SpanStatus.OK)
        except Exception as exc:
            span.record_exception(exc)
            raise
        finally:
            end = utcnow()
            latency = (end - start).total_seconds() * 1000.0
            usage_dict = ctx.get("token_usage")
            usage = (
                TokenUsage.from_dict(usage_dict)
                if isinstance(usage_dict, dict)
                else None
            )
            evt = PromptEvent(
                trace_id=span.trace_id,
                span_id=span.id,
                model=model,
                provider=provider,
                prompt=prompt,
                response=ctx.get("response"),
                token_usage=usage,
                latency_ms=latency,
                finish_reason=ctx.get("finish_reason"),
                system_prompt=system_prompt,
            )
            await _client.backend.save_event(evt)
            if usage:
                span.set_attribute("llm.total_tokens", usage.total_tokens)
            span.set_attribute("llm.latency_ms", latency)

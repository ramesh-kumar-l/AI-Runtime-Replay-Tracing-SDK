"""@trace and @trace_async decorators for automatic span instrumentation."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any, TypeVar

from replay.core.enums import SpanStatus
from replay.sdk.client import get_client

F = TypeVar("F", bound=Callable[..., Any])


def trace(
    func: F | None = None,
    *,
    name: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> Any:
    """Instrument a synchronous function with a trace span.

    Can be used as ``@trace`` or ``@trace(name="custom", attributes={...})``.
    """

    def decorator(fn: F) -> F:
        span_name = name or fn.__qualname__

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            client = get_client()
            if client is None or not client.config.enabled or client._tracer is None:
                return fn(*args, **kwargs)
            with client.tracer.start_span(span_name, attributes=attributes) as span:
                try:
                    result = fn(*args, **kwargs)
                    span.set_status(SpanStatus.OK)
                    return result
                except Exception as exc:
                    span.record_exception(exc)
                    raise

        return wrapper  # type: ignore[return-value]

    if func is not None:
        return decorator(func)
    return decorator


def trace_async(
    func: F | None = None,
    *,
    name: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> Any:
    """Instrument an async function with a trace span."""

    def decorator(fn: F) -> F:
        span_name = name or fn.__qualname__

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            client = get_client()
            if client is None or not client.config.enabled or client._tracer is None:
                return await fn(*args, **kwargs)
            async with client.tracer.start_span_async(
                span_name, attributes=attributes
            ) as span:
                try:
                    result = await fn(*args, **kwargs)
                    span.set_status(SpanStatus.OK)
                    return result
                except Exception as exc:
                    span.record_exception(exc)
                    raise

        return wrapper  # type: ignore[return-value]

    if func is not None:
        return decorator(func)
    return decorator

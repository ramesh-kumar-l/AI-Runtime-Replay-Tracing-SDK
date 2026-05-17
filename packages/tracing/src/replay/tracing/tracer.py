"""Tracer — the central object for creating and managing spans."""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from typing import Any, AsyncGenerator, Generator, Optional

from replay.core.enums import SpanKind
from replay.core.utils import generate_trace_id
from replay.tracing.processor import CompositeSpanProcessor, SpanProcessor
from replay.tracing.sampling import AlwaysOnSampler, Sampler
from replay.tracing.span import LiveSpan, get_current_span


class Tracer:
    """Creates and manages spans within a trace.

    A single Tracer instance is typically shared across an application (singleton
    via :class:`replay.sdk.ReplayClient`).  It is safe to use from multiple
    async tasks and threads simultaneously.

    Usage::

        tracer = Tracer(service_name="my-service")

        with tracer.start_span("my-operation") as span:
            span.set_attribute("key", "value")
            ...

        # async variant
        async with tracer.start_span_async("async-op") as span:
            ...
    """

    def __init__(
        self,
        service_name: str = "unknown",
        processors: Optional[list[SpanProcessor]] = None,
        sampler: Optional[Sampler] = None,
    ) -> None:
        self.service_name = service_name
        self._processor = CompositeSpanProcessor(processors or [])
        self._sampler: Sampler = sampler or AlwaysOnSampler()

    def add_processor(self, processor: SpanProcessor) -> None:
        self._processor.add(processor)

    # ------------------------------------------------------------------
    # Span creation (sync context manager)
    # ------------------------------------------------------------------

    @contextmanager
    def start_span(
        self,
        name: str,
        *,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        parent: Optional[LiveSpan] = None,
    ) -> Generator[LiveSpan, None, None]:
        """Start a span as a synchronous context manager."""
        parent_span = parent or get_current_span()
        effective_trace_id = (
            trace_id
            or (parent_span.trace_id if parent_span else None)
            or generate_trace_id()
        )
        if not self._sampler.should_sample(effective_trace_id, name):
            # Return a no-op span that records nothing.
            yield _NoOpSpan(name, effective_trace_id)
            return

        span = LiveSpan(
            name=name,
            trace_id=effective_trace_id,
            parent_span_id=parent_span.id if parent_span else None,
            kind=kind,
            attributes=attributes,
        )
        self._processor.on_start(span)
        try:
            with span:
                yield span
        finally:
            finished = span._to_immutable()
            self._processor.on_end(finished)

    # ------------------------------------------------------------------
    # Span creation (async context manager)
    # ------------------------------------------------------------------

    @asynccontextmanager
    async def start_span_async(
        self,
        name: str,
        *,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        parent: Optional[LiveSpan] = None,
    ) -> AsyncGenerator[LiveSpan, None]:
        """Start a span as an asynchronous context manager."""
        parent_span = parent or get_current_span()
        effective_trace_id = (
            trace_id
            or (parent_span.trace_id if parent_span else None)
            or generate_trace_id()
        )
        if not self._sampler.should_sample(effective_trace_id, name):
            yield _NoOpSpan(name, effective_trace_id)  # type: ignore[misc]
            return

        span = LiveSpan(
            name=name,
            trace_id=effective_trace_id,
            parent_span_id=parent_span.id if parent_span else None,
            kind=kind,
            attributes=attributes,
        )
        self._processor.on_start(span)
        try:
            async with span:
                yield span
        finally:
            finished = span._to_immutable()
            self._processor.on_end(finished)

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        return await self._processor.force_flush(timeout_ms)

    async def shutdown(self) -> None:
        await self._processor.shutdown()


class _NoOpSpan(LiveSpan):
    """A span that records nothing — used when sampling says not to trace."""

    def __init__(self, name: str, trace_id: str) -> None:
        super().__init__(name=name, trace_id=trace_id)

    def set_attribute(self, key: str, value: Any) -> None:
        pass

    def add_event(self, name: str, attributes: Optional[dict[str, Any]] = None) -> None:
        pass

    def set_status(self, status: Any, message: Optional[str] = None) -> None:
        pass

"""SpanProcessor abstraction — modelled after the OpenTelemetry processor contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from replay.core.models import Span
from replay.tracing.span import LiveSpan


class SpanProcessor(ABC):
    """Hooks called at span lifecycle events.

    Processors form a pipeline. Add multiple processors to a Tracer and they
    are called in registration order.
    """

    def on_start(self, span: LiveSpan) -> None:  # noqa: B027
        """Called immediately when a span is started. Default is no-op."""

    @abstractmethod
    def on_end(self, span: Span) -> None:
        """Called once a span has been ended and converted to its immutable form."""

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        """Flush any buffered spans. Returns True if all spans were flushed."""
        return True

    async def shutdown(self) -> None:  # noqa: B027
        """Perform any cleanup. Called once when the tracer shuts down."""


class CompositeSpanProcessor(SpanProcessor):
    """Fans out lifecycle events to a list of child processors."""

    def __init__(self, processors: list[SpanProcessor]) -> None:
        self._processors = list(processors)

    def add(self, processor: SpanProcessor) -> None:
        self._processors.append(processor)

    def on_start(self, span: LiveSpan) -> None:
        for p in self._processors:
            p.on_start(span)

    def on_end(self, span: Span) -> None:
        for p in self._processors:
            p.on_end(span)

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        results = [await p.force_flush(timeout_ms) for p in self._processors]
        return all(results)

    async def shutdown(self) -> None:
        for p in self._processors:
            await p.shutdown()

"""LiveSpan — a mutable span that converts to an immutable core.Span on end()."""

from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, Generator, Optional

from replay.core.enums import SpanKind, SpanStatus
from replay.core.models import Span, SpanEvent
from replay.core.utils import generate_span_id, utcnow

# The currently active span in this async context / thread.
_current_span: ContextVar[Optional["LiveSpan"]] = ContextVar("_current_span", default=None)


def get_current_span() -> Optional["LiveSpan"]:
    return _current_span.get()


class LiveSpan:
    """A mutable span that is active during execution.

    On :meth:`end`, it freezes into an immutable :class:`replay.core.Span`.
    """

    def __init__(
        self,
        name: str,
        trace_id: str,
        parent_span_id: Optional[str] = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[dict[str, Any]] = None,
    ) -> None:
        self.id = generate_span_id()
        self.trace_id = trace_id
        self.parent_span_id = parent_span_id
        self.name = name
        self.kind = kind
        self.start_time: datetime = utcnow()
        self.end_time: Optional[datetime] = None
        self.status: SpanStatus = SpanStatus.UNSET
        self.status_message: Optional[str] = None
        self.attributes: dict[str, Any] = dict(attributes or {})
        self.events: list[SpanEvent] = []
        self._ended = False
        self._ctx_token: Optional[Token["LiveSpan | None"]] = None

    # ------------------------------------------------------------------
    # Mutation helpers
    # ------------------------------------------------------------------

    def set_attribute(self, key: str, value: Any) -> None:
        if not self._ended:
            self.attributes[key] = value

    def add_event(self, name: str, attributes: Optional[dict[str, Any]] = None) -> None:
        if not self._ended:
            self.events.append(SpanEvent(name=name, attributes=attributes or {}))

    def set_status(self, status: SpanStatus, message: Optional[str] = None) -> None:
        if not self._ended:
            self.status = status
            self.status_message = message

    def record_exception(self, exc: BaseException) -> None:
        self.add_event(
            "exception",
            {
                "exception.type": type(exc).__name__,
                "exception.message": str(exc),
            },
        )
        self.set_status(SpanStatus.ERROR, str(exc))

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def end(self) -> Span:
        if not self._ended:
            self.end_time = utcnow()
            self._ended = True
        return self._to_immutable()

    def _to_immutable(self) -> Span:
        return Span(
            id=self.id,
            trace_id=self.trace_id,
            parent_span_id=self.parent_span_id,
            name=self.name,
            kind=self.kind,
            start_time=self.start_time,
            end_time=self.end_time,
            status=self.status,
            status_message=self.status_message,
            attributes=dict(self.attributes),
            events=list(self.events),
        )

    # ------------------------------------------------------------------
    # Context manager protocol (sync)
    # ------------------------------------------------------------------

    def __enter__(self) -> "LiveSpan":
        self._ctx_token = _current_span.set(self)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if exc_val is not None:
            self.record_exception(exc_val)
        self.end()
        if self._ctx_token is not None:
            _current_span.reset(self._ctx_token)

    # ------------------------------------------------------------------
    # Context manager protocol (async)
    # ------------------------------------------------------------------

    async def __aenter__(self) -> "LiveSpan":
        self._ctx_token = _current_span.set(self)
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if exc_val is not None:
            self.record_exception(exc_val)
        self.end()
        if self._ctx_token is not None:
            _current_span.reset(self._ctx_token)

    def __repr__(self) -> str:
        return f"LiveSpan(name={self.name!r}, id={self.id!r}, ended={self._ended})"

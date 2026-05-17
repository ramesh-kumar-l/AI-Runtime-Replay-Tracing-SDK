from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class SpanContext:
    """Immutable identity of a single span within a distributed trace."""

    trace_id: str
    span_id: str
    is_remote: bool = False
    trace_flags: int = 1  # bit 0 = sampled

    @property
    def is_valid(self) -> bool:
        return bool(self.trace_id) and bool(self.span_id)

    @property
    def is_sampled(self) -> bool:
        return bool(self.trace_flags & 1)

    def to_traceparent(self, version: str = "00") -> str:
        """Encode as W3C traceparent header value."""
        return f"{version}-{self.trace_id}-{self.span_id}-{self.trace_flags:02x}"

    @classmethod
    def from_traceparent(cls, header: str) -> Optional["SpanContext"]:
        """Parse a W3C traceparent header. Returns None on invalid input."""
        parts = header.strip().split("-")
        if len(parts) < 4:
            return None
        try:
            flags = int(parts[3], 16)
        except ValueError:
            return None
        return cls(trace_id=parts[1], span_id=parts[2], trace_flags=flags)

    INVALID: "SpanContext"


SpanContext.INVALID = SpanContext(trace_id="", span_id="", trace_flags=0)  # type: ignore[attr-defined]


@dataclass
class TraceContext:
    """W3C trace context propagation carrier (header dict interface)."""

    traceparent: Optional[str] = None
    tracestate: Optional[str] = None

    def to_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.traceparent:
            headers["traceparent"] = self.traceparent
        if self.tracestate:
            headers["tracestate"] = self.tracestate
        return headers

    @classmethod
    def from_headers(cls, headers: dict[str, str]) -> "TraceContext":
        return cls(
            traceparent=headers.get("traceparent") or headers.get("Traceparent"),
            tracestate=headers.get("tracestate") or headers.get("Tracestate"),
        )

    def span_context(self) -> Optional[SpanContext]:
        if not self.traceparent:
            return None
        return SpanContext.from_traceparent(self.traceparent)

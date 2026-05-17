"""replay.testing — test utilities, fixtures, and factories for the Replay SDK."""

from replay.testing.assertions import (
    assert_span_has,
    assert_spans_ordered_by_time,
    assert_trace_valid,
)
from replay.testing.factories import PromptEventFactory, SpanFactory, TraceFactory
from replay.testing.fixtures import CollectorProcessor

__all__ = [
    "CollectorProcessor",
    "PromptEventFactory",
    "SpanFactory",
    "TraceFactory",
    "assert_span_has",
    "assert_spans_ordered_by_time",
    "assert_trace_valid",
]

__version__ = "0.1.0"

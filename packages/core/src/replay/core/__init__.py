"""replay.core — foundational types, schemas, and exceptions for the Replay SDK."""

from replay.core.context import SpanContext, TraceContext
from replay.core.enums import DiffKind, EventType, ReplayMode, SpanKind, SpanStatus
from replay.core.events import (
    BaseEvent,
    MemoryEvent,
    PromptEvent,
    TokenUsage,
    ToolCallEvent,
)
from replay.core.exceptions import (
    ConfigurationError,
    ReplayError,
    ReplayExecutionError,
    SchemaVersionError,
    SpanNotFoundError,
    StorageError,
    TraceNotFoundError,
    TracingError,
)
from replay.core.models import Span, SpanEvent, Trace, TraceEvent, TraceMetadata
from replay.core.replay_models import (
    ReplayCheckpoint,
    ReplayConfig,
    ReplayResult,
    SpanDiff,
)
from replay.core.utils import generate_span_id, generate_trace_id, ms_between, utcnow

__all__ = [  # noqa: RUF022
    # context
    "SpanContext",
    "TraceContext",
    # enums
    "DiffKind",
    "EventType",
    "ReplayMode",
    "SpanKind",
    "SpanStatus",
    # events
    "BaseEvent",
    "MemoryEvent",
    "PromptEvent",
    "ToolCallEvent",
    "TokenUsage",
    # exceptions
    "ConfigurationError",
    "ReplayError",
    "ReplayExecutionError",
    "SchemaVersionError",
    "SpanNotFoundError",
    "StorageError",
    "TraceNotFoundError",
    "TracingError",
    # models
    "Span",
    "SpanEvent",
    "Trace",
    "TraceEvent",
    "TraceMetadata",
    # replay models
    "ReplayCheckpoint",
    "ReplayConfig",
    "ReplayResult",
    "SpanDiff",
    # utils
    "generate_span_id",
    "generate_trace_id",
    "ms_between",
    "utcnow",
]

__version__ = "0.1.0"

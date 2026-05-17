"""replay.sdk — the developer-facing SDK for AI runtime tracing and replay."""

from replay.sdk.client import ReplayClient, get_client
from replay.sdk.config import ReplayConfig
from replay.sdk.context import (
    add_span_attribute,
    add_span_event,
    current_span,
    current_span_id,
    current_trace_id,
)
from replay.sdk.decorators import trace, trace_async
from replay.sdk.llm import trace_prompt
from replay.sdk.tools import trace_tool

__all__ = [
    "ReplayClient",
    "ReplayConfig",
    "add_span_attribute",
    "add_span_event",
    "current_span",
    "current_span_id",
    "current_trace_id",
    "get_client",
    "trace",
    "trace_async",
    "trace_prompt",
    "trace_tool",
]

__version__ = "0.1.0"

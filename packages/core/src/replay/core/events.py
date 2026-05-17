from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from replay.core.enums import EventType
from replay.core.utils import generate_span_id, utcnow


class BaseEvent(BaseModel):
    """Abstract base for all structured events attached to a trace."""

    id: str = Field(default_factory=generate_span_id)
    trace_id: str
    span_id: str
    event_type: EventType
    timestamp: datetime = Field(default_factory=utcnow)


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_dict(cls, d: dict[str, int]) -> TokenUsage:
        return cls(
            **{
                k: d.get(k, 0)
                for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            }
        )


class PromptEvent(BaseEvent):
    """Records a single LLM prompt/response exchange."""

    event_type: EventType = EventType.PROMPT
    model: str
    provider: str | None = None
    prompt: str
    response: str | None = None
    token_usage: TokenUsage | None = None
    latency_ms: float | None = None
    finish_reason: str | None = None
    temperature: float | None = None
    system_prompt: str | None = None


class ToolCallEvent(BaseEvent):
    """Records a single tool / function call and its result."""

    event_type: EventType = EventType.TOOL_CALL
    tool_name: str
    tool_input: dict[str, Any] = Field(default_factory=dict)
    tool_output: Any | None = None
    success: bool = True
    error_message: str | None = None
    duration_ms: float | None = None


class MemoryEvent(BaseEvent):
    """Records a read or write operation against an agent's memory."""

    event_type: EventType = EventType.MEMORY_READ
    memory_key: str
    value_summary: str | None = None
    operation: str = "read"  # "read" | "write" | "delete"


EVENT_TYPE_MAP: dict[EventType, type[BaseEvent]] = {
    EventType.PROMPT: PromptEvent,
    EventType.TOOL_CALL: ToolCallEvent,
    EventType.MEMORY_READ: MemoryEvent,
    EventType.MEMORY_WRITE: MemoryEvent,
}

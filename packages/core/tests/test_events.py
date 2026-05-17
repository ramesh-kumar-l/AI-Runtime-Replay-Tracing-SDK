import pytest

from replay.core.enums import EventType
from replay.core.events import PromptEvent, TokenUsage, ToolCallEvent
from replay.core.utils import generate_span_id, generate_trace_id


def test_prompt_event_defaults() -> None:
    evt = PromptEvent(
        trace_id=generate_trace_id(),
        span_id=generate_span_id(),
        model="gpt-4",
        prompt="Hello",
    )
    assert evt.event_type == EventType.PROMPT
    assert evt.response is None
    assert evt.token_usage is None


def test_prompt_event_with_usage() -> None:
    usage = TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30)
    evt = PromptEvent(
        trace_id=generate_trace_id(),
        span_id=generate_span_id(),
        model="claude-3",
        prompt="Hi",
        response="Hello!",
        token_usage=usage,
        latency_ms=250.0,
    )
    assert evt.token_usage is not None
    assert evt.token_usage.total_tokens == 30
    assert evt.latency_ms == pytest.approx(250.0)


def test_tool_call_event() -> None:
    evt = ToolCallEvent(
        trace_id=generate_trace_id(),
        span_id=generate_span_id(),
        tool_name="search",
        tool_input={"query": "AI observability"},
        tool_output={"results": []},
    )
    assert evt.event_type == EventType.TOOL_CALL
    assert evt.tool_name == "search"
    assert evt.success is True


def test_tool_call_event_failure() -> None:
    evt = ToolCallEvent(
        trace_id=generate_trace_id(),
        span_id=generate_span_id(),
        tool_name="db_query",
        tool_input={"sql": "SELECT ..."},
        success=False,
        error_message="Connection refused",
    )
    assert not evt.success
    assert evt.error_message == "Connection refused"


def test_token_usage_from_dict() -> None:
    usage = TokenUsage.from_dict(
        {"prompt_tokens": 5, "completion_tokens": 15, "total_tokens": 20}
    )
    assert usage.prompt_tokens == 5
    assert usage.total_tokens == 20

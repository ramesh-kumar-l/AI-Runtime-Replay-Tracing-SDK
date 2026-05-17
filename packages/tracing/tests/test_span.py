import pytest

from replay.core.enums import SpanStatus
from replay.core.utils import generate_trace_id
from replay.tracing.span import LiveSpan, get_current_span


def test_live_span_ends_on_context_exit() -> None:
    span = LiveSpan(name="test", trace_id=generate_trace_id())
    with span:
        assert not span._ended
    assert span._ended


def test_live_span_sets_current_span() -> None:
    span = LiveSpan(name="outer", trace_id=generate_trace_id())
    assert get_current_span() is None
    with span:
        assert get_current_span() is span
    assert get_current_span() is None


def test_nested_spans_restore_parent() -> None:
    outer = LiveSpan(name="outer", trace_id=generate_trace_id())
    inner = LiveSpan(name="inner", trace_id=generate_trace_id())
    with outer:
        with inner:
            assert get_current_span() is inner
        assert get_current_span() is outer


def test_exception_records_error_status() -> None:
    span = LiveSpan(name="failing", trace_id=generate_trace_id())
    with pytest.raises(RuntimeError):
        with span:
            raise RuntimeError("boom")
    assert span.status == SpanStatus.ERROR
    assert "boom" in (span.status_message or "")


def test_span_converts_to_immutable() -> None:
    span = LiveSpan(name="test", trace_id=generate_trace_id())
    span.set_attribute("key", "val")
    with span:
        pass
    immutable = span._to_immutable()
    assert immutable.name == "test"
    assert immutable.attributes["key"] == "val"
    assert immutable.end_time is not None


async def test_async_span_context_manager() -> None:
    span = LiveSpan(name="async-op", trace_id=generate_trace_id())
    async with span:
        assert get_current_span() is span
    assert span._ended
    assert get_current_span() is None

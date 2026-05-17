import pytest

from replay.core.enums import SpanStatus
from replay.core.models import Span
from replay.sdk.decorators import trace, trace_async
from replay.tracing.processor import SpanProcessor


class _Collector(SpanProcessor):
    def __init__(self) -> None:
        self.spans: list[Span] = []

    def on_end(self, span: Span) -> None:
        self.spans.append(span)


async def test_trace_async_decorator(client) -> None:
    collector = _Collector()
    client.tracer.add_processor(collector)

    @trace_async
    async def my_func(x: int) -> int:
        return x * 2

    result = await my_func(5)
    assert result == 10
    assert len(collector.spans) == 1
    assert "my_func" in collector.spans[0].name


async def test_trace_sync_decorator(client) -> None:
    collector = _Collector()
    client.tracer.add_processor(collector)

    @trace
    def compute(x: int) -> int:
        return x + 1

    assert compute(3) == 4
    assert len(collector.spans) == 1


async def test_trace_decorator_records_error(client) -> None:
    collector = _Collector()
    client.tracer.add_processor(collector)

    @trace
    def will_fail() -> None:
        raise ValueError("test error")

    with pytest.raises(ValueError):
        will_fail()

    assert collector.spans[0].status == SpanStatus.ERROR


async def test_trace_without_client_is_transparent() -> None:
    import replay.sdk.client as _m

    original = _m._global_client
    _m._global_client = None
    try:

        @trace
        def passthrough(x: int) -> int:
            return x

        assert passthrough(7) == 7
    finally:
        _m._global_client = original

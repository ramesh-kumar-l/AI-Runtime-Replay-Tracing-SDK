from replay.core.enums import SpanStatus
from replay.core.models import Span
from replay.tracing.processor import SpanProcessor
from replay.tracing.span import LiveSpan
from replay.tracing.tracer import Tracer


class _Collector(SpanProcessor):
    def __init__(self) -> None:
        self.spans: list[Span] = []

    def on_end(self, span: Span) -> None:
        self.spans.append(span)


def test_tracer_sync_span_collected() -> None:
    collector = _Collector()
    tracer = Tracer(processors=[collector])
    with tracer.start_span("op"):
        pass
    assert len(collector.spans) == 1
    assert collector.spans[0].name == "op"


def test_tracer_nested_spans_parent_child() -> None:
    collector = _Collector()
    tracer = Tracer(processors=[collector])
    with tracer.start_span("parent") as parent:
        with tracer.start_span("child") as child:
            pass
    assert child.parent_span_id == parent.id


def test_tracer_span_error_status() -> None:
    import pytest
    collector = _Collector()
    tracer = Tracer(processors=[collector])
    with pytest.raises(ValueError):
        with tracer.start_span("fail"):
            raise ValueError("oops")
    assert collector.spans[0].status == SpanStatus.ERROR


async def test_tracer_async_span() -> None:
    collector = _Collector()
    tracer = Tracer(processors=[collector])
    async with tracer.start_span_async("async-op") as span:
        span.set_attribute("x", 1)
    assert len(collector.spans) == 1
    assert collector.spans[0].attributes["x"] == 1


def test_tracer_attributes_on_span() -> None:
    collector = _Collector()
    tracer = Tracer(processors=[collector])
    with tracer.start_span("op", attributes={"init": True}) as span:
        span.set_attribute("runtime", "value")
    result = collector.spans[0]
    assert result.attributes["init"] is True
    assert result.attributes["runtime"] == "value"

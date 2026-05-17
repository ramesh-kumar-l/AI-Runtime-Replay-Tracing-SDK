"""Benchmark: span creation throughput.

Run with: uv run pytest benchmarks/ --benchmark-only
Requires: pip install pytest-benchmark
"""

from replay.core.models import Span
from replay.tracing.processor import SpanProcessor
from replay.tracing.tracer import Tracer


class _Noop(SpanProcessor):
    def on_end(self, span: Span) -> None:
        pass


def test_span_creation_throughput(benchmark):
    tracer = Tracer(processors=[_Noop()])

    def create_span():
        with tracer.start_span("bench"):
            pass

    benchmark(create_span)


def test_span_with_attributes(benchmark):
    tracer = Tracer(processors=[_Noop()])

    def create_span():
        with tracer.start_span(
            "bench", attributes={"key": "value", "count": 42}
        ) as span:
            span.set_attribute("extra", True)

    benchmark(create_span)

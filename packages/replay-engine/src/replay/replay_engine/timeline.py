"""ReplayTimeline — an ordered sequence of spans for step-by-step replay."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from replay.core.models import Span, Trace


@dataclass
class TimelineStep:
    index: int
    span: Span
    depth: int = 0  # nesting depth in the span tree


class ReplayTimeline:
    """An ordered, iterable view of a trace's spans for replay.

    Spans are sorted by start_time ascending. The tree structure is preserved
    so depth information is available for rendering and step-limiting.
    """

    def __init__(self, trace: Trace) -> None:
        self._trace = trace
        self._steps = self._build_steps()

    def _build_steps(self) -> list[TimelineStep]:
        sorted_spans = sorted(self._trace.spans, key=lambda s: s.start_time)
        steps: list[TimelineStep] = []
        for idx, span in enumerate(sorted_spans):
            depth = self._depth(span.id)
            steps.append(TimelineStep(index=idx, span=span, depth=depth))
        return steps

    def _depth(self, span_id: str, _cache: dict[str, int] | None = None) -> int:
        if _cache is None:
            _cache = {}
        if span_id in _cache:
            return _cache[span_id]
        span = self._trace.get_span(span_id)
        if span is None or span.parent_span_id is None:
            _cache[span_id] = 0
            return 0
        d = 1 + self._depth(span.parent_span_id, _cache)
        _cache[span_id] = d
        return d

    def steps(self, max_steps: int | None = None) -> list[TimelineStep]:
        if max_steps is None:
            return list(self._steps)
        return self._steps[:max_steps]

    def __len__(self) -> int:
        return len(self._steps)

    def __iter__(self) -> Iterator[TimelineStep]:
        return iter(self._steps)

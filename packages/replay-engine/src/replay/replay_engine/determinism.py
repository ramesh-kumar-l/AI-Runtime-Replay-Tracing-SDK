"""DeterministicContext — suppresses sources of non-determinism during replay."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


class FrozenClock:
    """Returns timestamps from the original trace timeline, not wall-clock time."""

    def __init__(self, timestamps: list[datetime]) -> None:
        self._timestamps = iter(timestamps)
        self._last = datetime.now(UTC)

    def now(self) -> datetime:
        try:
            self._last = next(self._timestamps)
        except StopIteration:
            pass
        return self._last


class CallInterceptor:
    """In mock mode, returns recorded outputs instead of making live calls.

    The interceptor matches calls by (span_name, call_index) and returns the
    pre-recorded output.  If no recorded output exists, the call falls through
    to the real implementation.
    """

    def __init__(self, recorded_outputs: dict[str, list[Any]]) -> None:
        self._outputs = recorded_outputs
        self._call_counts: dict[str, int] = {}

    def intercept(self, span_name: str, live_fn: Any, *args: Any, **kwargs: Any) -> Any:
        idx = self._call_counts.get(span_name, 0)
        self._call_counts[span_name] = idx + 1
        if span_name in self._outputs and idx < len(self._outputs[span_name]):
            return self._outputs[span_name][idx]
        return live_fn(*args, **kwargs)


@dataclass
class DeterministicContext:
    """Encapsulates all replay determinism controls."""

    clock: FrozenClock | None = None
    interceptor: CallInterceptor | None = None
    rng_seed: int | None = None
    freeze_time: bool = True

    @classmethod
    def from_trace_timestamps(
        cls,
        timestamps: list[datetime],
        rng_seed: int | None = None,
        mock_outputs: dict[str, list[Any]] | None = None,
    ) -> DeterministicContext:
        clock = FrozenClock(timestamps) if timestamps else None
        interceptor = CallInterceptor(mock_outputs or {}) if mock_outputs else None
        return cls(
            clock=clock, interceptor=interceptor, rng_seed=rng_seed, freeze_time=True
        )

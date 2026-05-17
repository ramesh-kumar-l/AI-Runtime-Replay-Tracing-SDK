"""ReplayExecutor — steps through a ReplayTimeline one span at a time."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from replay.core.models import Span
from replay.core.replay_models import ReplayCheckpoint
from replay.replay_engine.determinism import DeterministicContext
from replay.replay_engine.snapshot import ReplaySnapshot
from replay.replay_engine.timeline import ReplayTimeline, TimelineStep

BeforeStepHook = Callable[[TimelineStep], Awaitable[None]]
AfterStepHook = Callable[[TimelineStep, Span], Awaitable[None]]


@dataclass
class ExecutionResult:
    steps_executed: int = 0
    replayed_spans: list[Span] = field(default_factory=list)
    checkpoints: list[ReplayCheckpoint] = field(default_factory=list)
    error: str | None = None


class ReplayExecutor:
    """Iterates through timeline steps, calling before/after hooks for each span."""

    def __init__(
        self,
        timeline: ReplayTimeline,
        deterministic_ctx: DeterministicContext | None = None,
        capture_checkpoints: bool = False,
        before_step: BeforeStepHook | None = None,
        after_step: AfterStepHook | None = None,
    ) -> None:
        self._timeline = timeline
        self._det_ctx = deterministic_ctx or DeterministicContext()
        self._capture_checkpoints = capture_checkpoints
        self._before_step = before_step
        self._after_step = after_step

    async def execute(self, max_steps: int | None = None) -> ExecutionResult:
        result = ExecutionResult()
        steps = self._timeline.steps(max_steps)

        for step in steps:
            try:
                if self._before_step:
                    await self._before_step(step)

                # Re-create the span using deterministic clock if available.
                span = self._replay_span(step.span)
                result.replayed_spans.append(span)

                if self._capture_checkpoints:
                    checkpoint = ReplaySnapshot.capture(span, step.index)
                    result.checkpoints.append(checkpoint)

                if self._after_step:
                    await self._after_step(step, span)

                result.steps_executed += 1

            except Exception as exc:
                result.error = f"Step {step.index} ({step.span.name!r}) failed: {exc}"
                break

        return result

    def _replay_span(self, original: Span) -> Span:
        """Reconstruct the span, optionally using a frozen clock for timestamps."""
        if self._det_ctx.clock and self._det_ctx.freeze_time:
            start = self._det_ctx.clock.now()
            end = self._det_ctx.clock.now() if original.end_time else None
        else:
            start = original.start_time
            end = original.end_time

        return Span(
            id=original.id,
            trace_id=original.trace_id,
            parent_span_id=original.parent_span_id,
            name=original.name,
            kind=original.kind,
            start_time=start,
            end_time=end,
            status=original.status,
            status_message=original.status_message,
            attributes=dict(original.attributes),
            events=list(original.events),
        )

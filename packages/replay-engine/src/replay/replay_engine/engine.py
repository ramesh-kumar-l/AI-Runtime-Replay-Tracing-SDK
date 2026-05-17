"""ReplayEngine — the top-level orchestrator for deterministic trace replay."""

from __future__ import annotations

from replay.core.models import Trace
from replay.core.replay_models import ReplayConfig, ReplayResult
from replay.core.utils import utcnow
from replay.replay_engine.determinism import DeterministicContext
from replay.replay_engine.differ import ReplayDiffer
from replay.replay_engine.executor import ReplayExecutor
from replay.replay_engine.timeline import ReplayTimeline
from replay.storage.base import StorageBackend


class ReplayEngine:
    """Orchestrates the full replay lifecycle for a stored trace.

    The engine:
    1. Loads the original trace from storage.
    2. Builds a ReplayTimeline (ordered spans).
    3. Constructs a DeterministicContext (frozen clock, optional mock interceptor).
    4. Runs the ReplayExecutor step-by-step.
    5. Diffs the replayed trace against the original.
    6. Returns a ReplayResult.

    Usage::

        engine = ReplayEngine(backend)
        result = await engine.replay(trace_id)
        if not result.deterministic:
            for diff in result.diffs:
                print(diff)
    """

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend
        self._differ = ReplayDiffer()

    async def replay(
        self,
        trace_id: str,
        config: ReplayConfig | None = None,
    ) -> ReplayResult:
        cfg = config or ReplayConfig()
        started_at = utcnow()

        original = await self._backend.get_trace(trace_id)
        if original is None:
            return ReplayResult(
                original_trace=Trace(
                    id=trace_id,
                    root_span_id="unknown",
                    spans=[],
                ),
                error=f"Trace {trace_id!r} not found in storage.",
                started_at=started_at,
                completed_at=utcnow(),
                config=cfg,
            )

        timeline = ReplayTimeline(original)

        timestamps = [
            ts
            for span in sorted(original.spans, key=lambda s: s.start_time)
            for ts in ([span.start_time] + ([span.end_time] if span.end_time else []))
        ]

        det_ctx = DeterministicContext.from_trace_timestamps(
            timestamps=timestamps if cfg.freeze_time else [],
            rng_seed=cfg.rng_seed,
        )

        executor = ReplayExecutor(
            timeline=timeline,
            deterministic_ctx=det_ctx,
            capture_checkpoints=cfg.capture_checkpoints,
        )

        exec_result = await executor.execute(max_steps=cfg.max_steps)

        if exec_result.error:
            return ReplayResult(
                original_trace=original,
                error=exec_result.error,
                steps_executed=exec_result.steps_executed,
                started_at=started_at,
                completed_at=utcnow(),
                config=cfg,
            )

        replayed_trace = Trace(
            id=original.id,
            root_span_id=original.root_span_id,
            spans=exec_result.replayed_spans,
            metadata=original.metadata,
            created_at=original.created_at,
            schema_version=original.schema_version,
        )

        diffs = self._differ.diff(original, replayed_trace)

        return ReplayResult(
            original_trace=original,
            replayed_trace=replayed_trace,
            diffs=diffs,
            checkpoints=exec_result.checkpoints,
            deterministic=len(diffs) == 0,
            steps_executed=exec_result.steps_executed,
            mock_mode=cfg.mock_external_calls,
            config=cfg,
            started_at=started_at,
            completed_at=utcnow(),
        )

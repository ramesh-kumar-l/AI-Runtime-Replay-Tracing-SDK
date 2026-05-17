"""ReplaySnapshot — captures and restores span state for checkpoint-based replay."""

from __future__ import annotations

from typing import Any

from replay.core.models import Span
from replay.core.replay_models import ReplayCheckpoint
from replay.core.utils import generate_span_id, utcnow


class ReplaySnapshot:
    """Captures the state of a span for use as a replay checkpoint."""

    @staticmethod
    def capture(span: Span, step_index: int) -> ReplayCheckpoint:
        state: dict[str, Any] = {
            "span_id": span.id,
            "name": span.name,
            "status": span.status.value,
            "attributes": dict(span.attributes),
            "event_count": len(span.events),
            "duration_ms": span.duration_ms,
        }
        return ReplayCheckpoint(
            checkpoint_id=generate_span_id(),
            trace_id=span.trace_id,
            span_id=span.id,
            step_index=step_index,
            state_snapshot=state,
            created_at=utcnow(),
        )

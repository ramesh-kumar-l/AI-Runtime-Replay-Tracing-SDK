from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from replay.core.enums import DiffKind, ReplayMode
from replay.core.models import Trace
from replay.core.utils import generate_span_id, utcnow


class SpanDiff(BaseModel):
    """A single detected difference between an original and replayed span."""

    kind: DiffKind
    span_id: str
    span_name: Optional[str] = None
    field: Optional[str] = None
    original_value: Optional[Any] = None
    replayed_value: Optional[Any] = None


class ReplayCheckpoint(BaseModel):
    """A snapshot of execution state at a specific replay step."""

    checkpoint_id: str = Field(default_factory=generate_span_id)
    trace_id: str
    span_id: str
    step_index: int
    state_snapshot: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)


class ReplayConfig(BaseModel):
    """Configuration for a single replay run."""

    mode: ReplayMode = ReplayMode.FULL
    max_steps: Optional[int] = None
    mock_external_calls: bool = False
    capture_checkpoints: bool = False
    freeze_time: bool = True
    rng_seed: Optional[int] = None


class ReplayResult(BaseModel):
    """The complete result of a replay execution."""

    replay_id: str = Field(default_factory=generate_span_id)
    original_trace: Trace
    replayed_trace: Optional[Trace] = None
    diffs: list[SpanDiff] = Field(default_factory=list)
    checkpoints: list[ReplayCheckpoint] = Field(default_factory=list)
    deterministic: bool = False
    steps_executed: int = 0
    mock_mode: bool = False
    config: ReplayConfig = Field(default_factory=ReplayConfig)
    started_at: datetime = Field(default_factory=utcnow)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

    @property
    def succeeded(self) -> bool:
        return self.error is None and self.replayed_trace is not None

    @property
    def has_diffs(self) -> bool:
        return len(self.diffs) > 0

    @property
    def duration_ms(self) -> Optional[float]:
        if self.completed_at is None:
            return None
        return (self.completed_at - self.started_at).total_seconds() * 1000.0

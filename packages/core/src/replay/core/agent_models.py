"""Multi-agent tracing models — agent identity and workflow correlation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from replay.core.enums import AgentRole, WorkflowStatus
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


class AgentInfo(BaseModel):
    """Identity and capability descriptor for a single agent."""

    agent_id: str = Field(default_factory=generate_span_id)
    name: str
    role: AgentRole
    model: str | None = None
    provider: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"frozen": True}


class WorkflowSpanLink(BaseModel):
    """A directed relationship between a span in one trace and an agent."""

    trace_id: str
    span_id: str
    agent_id: str
    relationship: str  # "calls" | "delegates_to" | "receives_from"

    model_config = {"frozen": True}


class WorkflowTrace(BaseModel):
    """Correlation envelope grouping multiple agent traces into one workflow."""

    workflow_id: str = Field(default_factory=generate_trace_id)
    name: str
    status: WorkflowStatus = WorkflowStatus.PENDING
    agent_ids: list[str] = Field(default_factory=list)
    root_trace_id: str
    span_links: list[WorkflowSpanLink] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=utcnow)
    ended_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"frozen": True}

    @property
    def duration_ms(self) -> float | None:
        if self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds() * 1000.0

    def with_status(
        self, status: WorkflowStatus, ended_at: datetime | None = None
    ) -> WorkflowTrace:
        return self.model_copy(update={"status": status, "ended_at": ended_at})

    def add_agent(self, agent_id: str) -> WorkflowTrace:
        return self.model_copy(update={"agent_ids": [*self.agent_ids, agent_id]})

    def add_link(self, link: WorkflowSpanLink) -> WorkflowTrace:
        return self.model_copy(update={"span_links": [*self.span_links, link]})

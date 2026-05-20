import pytest

from replay.core.agent_models import AgentInfo, WorkflowSpanLink, WorkflowTrace
from replay.core.enums import AgentRole, WorkflowStatus
from replay.core.utils import generate_span_id, generate_trace_id, utcnow


def test_agent_info_defaults() -> None:
    agent = AgentInfo(name="planner", role=AgentRole.ORCHESTRATOR)
    assert agent.role == AgentRole.ORCHESTRATOR
    assert len(agent.agent_id) == 16
    assert agent.model is None
    assert agent.capabilities == []


def test_agent_info_frozen() -> None:
    agent = AgentInfo(name="planner", role=AgentRole.ORCHESTRATOR)
    try:
        agent.name = "changed"  # type: ignore[misc]
        assert False, "Should have raised"
    except Exception:
        pass


def test_workflow_trace_defaults() -> None:
    wf = WorkflowTrace(name="research-workflow", root_trace_id=generate_trace_id())
    assert wf.status == WorkflowStatus.PENDING
    assert len(wf.workflow_id) == 32
    assert wf.agent_ids == []
    assert wf.span_links == []
    assert wf.duration_ms is None


def test_workflow_trace_with_status() -> None:
    wf = WorkflowTrace(name="wf", root_trace_id=generate_trace_id())
    ended = utcnow()
    wf2 = wf.with_status(WorkflowStatus.COMPLETED, ended_at=ended)
    assert wf2.status == WorkflowStatus.COMPLETED
    assert wf2.ended_at == ended
    assert wf.status == WorkflowStatus.PENDING  # original unchanged


def test_workflow_trace_add_agent() -> None:
    wf = WorkflowTrace(name="wf", root_trace_id=generate_trace_id())
    agent_id = generate_span_id()
    wf2 = wf.add_agent(agent_id)
    assert agent_id in wf2.agent_ids
    assert wf.agent_ids == []


def test_workflow_trace_add_link() -> None:
    wf = WorkflowTrace(name="wf", root_trace_id=generate_trace_id())
    link = WorkflowSpanLink(
        trace_id=generate_trace_id(),
        span_id=generate_span_id(),
        agent_id=generate_span_id(),
        relationship="calls",
    )
    wf2 = wf.add_link(link)
    assert len(wf2.span_links) == 1
    assert wf2.span_links[0].relationship == "calls"


def test_workflow_duration_ms() -> None:
    from datetime import timedelta

    from replay.core.utils import utcnow

    start = utcnow()
    end = start + timedelta(milliseconds=250)
    wf = WorkflowTrace(
        name="wf",
        root_trace_id=generate_trace_id(),
        started_at=start,
        ended_at=end,
    )
    assert wf.duration_ms == pytest.approx(250.0, abs=1.0)


def test_span_agent_fields() -> None:
    from replay.core.models import Span
    from replay.core.utils import utcnow

    span = Span(
        trace_id=generate_trace_id(),
        name="plan",
        start_time=utcnow(),
        agent_id=generate_span_id(),
        workflow_id=generate_trace_id(),
    )
    assert span.agent_id is not None
    assert span.workflow_id is not None


def test_trace_metadata_agent_fields() -> None:
    from replay.core.models import TraceMetadata

    meta = TraceMetadata(
        service_name="agent-svc",
        agent_id=generate_span_id(),
        agent_role=AgentRole.WORKER,
    )
    assert meta.agent_role == AgentRole.WORKER



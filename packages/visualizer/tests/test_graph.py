from datetime import timedelta

from replay.core.enums import SpanKind, SpanStatus
from replay.core.models import Span, Trace
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.visualizer.graph import ExecutionGraph
from replay.visualizer.renderers import AsciiRenderer, JSONRenderer, MermaidRenderer
from replay.visualizer.service import VisualizerService


def make_span(
    trace_id: str,
    name: str,
    parent_id: str | None = None,
    status: SpanStatus = SpanStatus.OK,
    duration_ms: float = 100.0,
    agent_id: str | None = None,
) -> Span:
    start = utcnow()
    end = start + timedelta(milliseconds=duration_ms)
    return Span(
        trace_id=trace_id,
        name=name,
        parent_span_id=parent_id,
        status=status,
        start_time=start,
        end_time=end,
        agent_id=agent_id,
    )


def make_trace(num_children: int = 2) -> Trace:
    tid = generate_trace_id()
    root = make_span(tid, "root", duration_ms=500.0)
    spans = [root]
    for i in range(num_children):
        spans.append(make_span(tid, f"child-{i}", parent_id=root.id, duration_ms=100.0))
    return Trace(id=tid, root_span_id=root.id, spans=spans)


def test_graph_from_trace_node_count() -> None:
    trace = make_trace(3)
    graph = ExecutionGraph.from_trace(trace)
    assert graph.node_count == 4  # root + 3 children


def test_graph_from_trace_edge_count() -> None:
    trace = make_trace(3)
    graph = ExecutionGraph.from_trace(trace)
    assert graph.edge_count == 3  # 3 parent-child edges


def test_graph_node_fields() -> None:
    trace = make_trace(1)
    graph = ExecutionGraph.from_trace(trace)
    root_node = graph.nodes[trace.root_span_id]
    assert root_node.label == "root"
    assert root_node.depth == 0


def test_critical_path_returns_nodes() -> None:
    trace = make_trace(2)
    graph = ExecutionGraph.from_trace(trace)
    path = graph.critical_path()
    assert len(path) >= 1
    assert path[0].label == "root"


def test_agent_subgraph() -> None:
    tid = generate_trace_id()
    agent_a = generate_span_id()
    agent_b = generate_span_id()
    root = make_span(tid, "root", agent_id=agent_a, duration_ms=200.0)
    child = make_span(tid, "child", parent_id=root.id, agent_id=agent_b, duration_ms=50.0)
    trace = Trace(id=tid, root_span_id=root.id, spans=[root, child])
    graph = ExecutionGraph.from_trace(trace)

    sub = graph.agent_subgraph(agent_a)
    assert len(sub.nodes) == 1
    assert root.id in sub.nodes


def test_mermaid_renderer_contains_span_names() -> None:
    trace = make_trace(1)
    graph = ExecutionGraph.from_trace(trace)
    output = MermaidRenderer().render(graph)
    assert "root" in output
    assert "graph TD" in output


def test_mermaid_renderer_error_status() -> None:
    tid = generate_trace_id()
    span = make_span(tid, "fail", status=SpanStatus.ERROR)
    trace = Trace(id=tid, root_span_id=span.id, spans=[span])
    graph = ExecutionGraph.from_trace(trace)
    output = MermaidRenderer().render(graph)
    assert "fail" in output


def test_json_renderer_structure() -> None:
    trace = make_trace(2)
    graph = ExecutionGraph.from_trace(trace)
    result = JSONRenderer().render(graph)
    assert "nodes" in result
    assert "links" in result
    assert result["metadata"]["node_count"] == 3


def test_ascii_renderer_output() -> None:
    trace = make_trace(2)
    graph = ExecutionGraph.from_trace(trace)
    output = AsciiRenderer().render(graph)
    assert "root" in output
    assert "child" in output


def test_service_render_trace_mermaid() -> None:
    trace = make_trace(2)
    svc = VisualizerService()
    output = svc.render_trace(trace, fmt="mermaid")
    assert "graph TD" in output


def test_service_render_trace_ascii() -> None:
    trace = make_trace(1)
    svc = VisualizerService()
    output = svc.render_trace(trace, fmt="ascii")
    assert "root" in output


def test_service_render_trace_json() -> None:
    import json as _json

    trace = make_trace(1)
    svc = VisualizerService()
    output = svc.render_trace(trace, fmt="json")
    data = _json.loads(output)
    assert data["metadata"]["node_count"] == 2


def test_service_render_trace_html() -> None:
    trace = make_trace(1)
    svc = VisualizerService()
    output = svc.render_trace(trace, fmt="html")
    assert "<!DOCTYPE html>" in output
    assert "mermaid" in output.lower()

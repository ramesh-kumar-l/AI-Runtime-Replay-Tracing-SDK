"""Execution graph — DAG built from spans and workflow span links."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from replay.core.enums import SpanKind, SpanStatus
from replay.core.models import Span, Trace

if TYPE_CHECKING:
    from replay.core.agent_models import WorkflowSpanLink


@dataclass(frozen=True)
class GraphNode:
    id: str
    label: str
    kind: SpanKind
    status: SpanStatus
    duration_ms: float | None
    agent_id: str | None
    workflow_id: str | None
    depth: int


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    relationship: str  # "parent-child" | "follows-from" | "cross-agent"


@dataclass
class ExecutionGraph:
    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_trace(cls, trace: Trace) -> ExecutionGraph:
        graph = cls()
        child_map = trace.span_tree()
        graph._add_subtree(trace, trace.root_span_id, child_map, depth=0)
        return graph

    @classmethod
    def from_workflow(
        cls,
        traces: list[Trace],
        links: list[WorkflowSpanLink],
    ) -> ExecutionGraph:
        graph = cls()
        for trace in traces:
            child_map = trace.span_tree()
            if trace.root_span_id:
                graph._add_subtree(trace, trace.root_span_id, child_map, depth=0)

        for link in links:
            if link.span_id in graph.nodes:
                graph.edges.append(
                    GraphEdge(
                        source=link.span_id,
                        target=link.agent_id,
                        relationship="cross-agent",
                    )
                )
        return graph

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    def critical_path(self) -> list[GraphNode]:
        """Return the sequence of nodes forming the longest-duration path."""
        children: dict[str, list[str]] = {}
        child_ids: set[str] = set()
        for edge in self.edges:
            if edge.relationship == "parent-child":
                children.setdefault(edge.source, []).append(edge.target)
                child_ids.add(edge.target)

        roots = [n for n in self.nodes if n not in child_ids]

        best_path: list[str] = []
        best_duration = -1.0

        def dfs(node_id: str, path: list[str], duration: float) -> None:
            nonlocal best_path, best_duration
            node = self.nodes.get(node_id)
            if node is None:
                return
            current_duration = duration + (node.duration_ms or 0.0)
            current_path = [*path, node_id]

            if node_id not in children or not children[node_id]:
                if current_duration > best_duration:
                    best_duration = current_duration
                    best_path = current_path
            else:
                for child_id in children[node_id]:
                    dfs(child_id, current_path, current_duration)

        for root in roots:
            dfs(root, [], 0.0)

        return [self.nodes[nid] for nid in best_path if nid in self.nodes]

    def agent_subgraph(self, agent_id: str) -> ExecutionGraph:
        """Return a new graph containing only nodes belonging to the given agent."""
        matching_ids = {
            nid for nid, node in self.nodes.items() if node.agent_id == agent_id
        }
        sub = ExecutionGraph()
        sub.nodes = {nid: self.nodes[nid] for nid in matching_ids}
        sub.edges = [
            e for e in self.edges if e.source in matching_ids and e.target in matching_ids
        ]
        return sub

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _add_subtree(
        self,
        trace: Trace,
        span_id: str,
        child_map: dict[str, list[Span]],
        depth: int,
    ) -> None:
        span = trace.get_span(span_id)
        if span is None:
            return
        node = GraphNode(
            id=span.id,
            label=span.name,
            kind=span.kind,
            status=span.status,
            duration_ms=span.duration_ms,
            agent_id=span.agent_id,
            workflow_id=span.workflow_id,
            depth=depth,
        )
        self.nodes[span.id] = node

        if span.parent_span_id and span.parent_span_id in self.nodes:
            self.edges.append(
                GraphEdge(
                    source=span.parent_span_id,
                    target=span.id,
                    relationship="parent-child",
                )
            )

        for child in child_map.get(span_id, []):
            self._add_subtree(trace, child.id, child_map, depth + 1)

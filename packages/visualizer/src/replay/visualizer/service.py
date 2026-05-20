"""VisualizerService — high-level API for trace/workflow visualization."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal

from replay.visualizer.graph import ExecutionGraph
from replay.visualizer.renderers import (
    AsciiRenderer,
    HTMLRenderer,
    JSONRenderer,
    MermaidRenderer,
)

if TYPE_CHECKING:
    from replay.core.agent_models import WorkflowSpanLink
    from replay.core.models import Trace
    from replay.storage.base import StorageBackend


RenderFormat = Literal["mermaid", "json", "ascii", "html"]


class VisualizerService:
    """Fetches traces from storage and renders execution graphs in various formats."""

    def __init__(self) -> None:
        self._mermaid = MermaidRenderer()
        self._json = JSONRenderer()
        self._ascii = AsciiRenderer()
        self._html = HTMLRenderer()

    async def visualize_trace(
        self,
        storage: StorageBackend,
        trace_id: str,
        fmt: RenderFormat = "mermaid",
    ) -> str:
        """Fetch a trace from storage and render it."""
        trace = await storage.get_trace(trace_id)
        if trace is None:
            raise ValueError(f"Trace {trace_id!r} not found")
        graph = ExecutionGraph.from_trace(trace)
        return self._render(graph, fmt)

    async def visualize_workflow(
        self,
        storage: StorageBackend,
        trace_ids: list[str],
        links: list[WorkflowSpanLink] | None = None,
        fmt: RenderFormat = "mermaid",
    ) -> str:
        """Fetch multiple traces and render them as a correlated workflow graph."""
        traces: list[Trace] = []
        for tid in trace_ids:
            t = await storage.get_trace(tid)
            if t is not None:
                traces.append(t)
        graph = ExecutionGraph.from_workflow(traces, links or [])
        return self._render(graph, fmt)

    def render_trace(
        self,
        trace: Trace,
        fmt: RenderFormat = "mermaid",
    ) -> str:
        """Render a trace without storage (in-process use)."""
        graph = ExecutionGraph.from_trace(trace)
        return self._render(graph, fmt)

    def _render(self, graph: ExecutionGraph, fmt: RenderFormat) -> str:
        if fmt == "mermaid":
            return self._mermaid.render(graph)
        if fmt == "json":
            return self._json.render_json_str(graph)
        if fmt == "ascii":
            return self._ascii.render(graph)
        if fmt == "html":
            return self._html.render(graph)
        raise ValueError(f"Unknown format: {fmt!r}")

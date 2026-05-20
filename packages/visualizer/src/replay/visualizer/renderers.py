"""Renderers — convert an ExecutionGraph to various output formats."""

from __future__ import annotations

import json
import textwrap
from typing import Any

from replay.core.enums import SpanStatus
from replay.visualizer.graph import ExecutionGraph, GraphEdge, GraphNode

_MERMAID_STYLE = {
    SpanStatus.OK: "fill:#d4edda,stroke:#28a745,color:#155724",
    SpanStatus.ERROR: "fill:#f8d7da,stroke:#dc3545,color:#721c24",
    SpanStatus.UNSET: "fill:#e2e3e5,stroke:#6c757d,color:#383d41",
}


class MermaidRenderer:
    """Renders an ExecutionGraph as a Mermaid flowchart diagram."""

    def render(self, graph: ExecutionGraph, direction: str = "TD") -> str:
        if not graph.nodes:
            return f"graph {direction}\n    empty[No spans]"

        lines: list[str] = [f"graph {direction}"]
        style_lines: list[str] = []

        safe_id_map: dict[str, str] = {}
        for i, node_id in enumerate(graph.nodes):
            safe_id_map[node_id] = f"n{i}"

        for node_id, node in graph.nodes.items():
            sid = safe_id_map[node_id]
            dur = f" {node.duration_ms:.0f}ms" if node.duration_ms is not None else ""
            label = f"{node.label}{dur}"
            label = label.replace('"', "'")
            shape_open, shape_close = self._node_shape(node)
            lines.append(f'    {sid}{shape_open}"{label}"{shape_close}')
            style = _MERMAID_STYLE.get(node.status, _MERMAID_STYLE[SpanStatus.UNSET])
            style_lines.append(f"    style {sid} {style}")

        for edge in graph.edges:
            src = safe_id_map.get(edge.source)
            tgt = safe_id_map.get(edge.target)
            if src is None or tgt is None:
                continue
            arrow = "-->" if edge.relationship == "parent-child" else "-.->"
            label = "" if edge.relationship == "parent-child" else f"|{edge.relationship}|"
            lines.append(f"    {src} {arrow}{label} {tgt}")

        return "\n".join(lines + style_lines)

    @staticmethod
    def _node_shape(node: GraphNode) -> tuple[str, str]:
        from replay.core.enums import SpanKind

        if node.kind == SpanKind.CLIENT:
            return "(", ")"
        if node.kind == SpanKind.SERVER:
            return "([", "])"
        if node.status == SpanStatus.ERROR:
            return "{{", "}}"
        return "[", "]"


class JSONRenderer:
    """Renders an ExecutionGraph as D3.js-compatible JSON (nodes + links)."""

    def render(self, graph: ExecutionGraph) -> dict[str, Any]:
        nodes = [
            {
                "id": node.id,
                "label": node.label,
                "kind": node.kind,
                "status": node.status,
                "duration_ms": node.duration_ms,
                "agent_id": node.agent_id,
                "workflow_id": node.workflow_id,
                "depth": node.depth,
            }
            for node in graph.nodes.values()
        ]
        links = [
            {
                "source": edge.source,
                "target": edge.target,
                "relationship": edge.relationship,
            }
            for edge in graph.edges
        ]
        return {
            "nodes": nodes,
            "links": links,
            "metadata": {
                "node_count": graph.node_count,
                "edge_count": graph.edge_count,
            },
        }

    def render_json_str(self, graph: ExecutionGraph, indent: int = 2) -> str:
        return json.dumps(self.render(graph), indent=indent)


class AsciiRenderer:
    """Renders an ExecutionGraph as an ASCII tree (sorted by depth)."""

    def render(self, graph: ExecutionGraph, width: int = 80) -> str:
        if not graph.nodes:
            return "(empty graph)"

        # Build parent → children map
        children: dict[str, list[str]] = {}
        child_ids: set[str] = set()
        for edge in graph.edges:
            if edge.relationship == "parent-child":
                children.setdefault(edge.source, []).append(edge.target)
                child_ids.add(edge.target)

        roots = [nid for nid in graph.nodes if nid not in child_ids]
        lines: list[str] = []

        def walk(node_id: str, prefix: str, is_last: bool) -> None:
            node = graph.nodes.get(node_id)
            if node is None:
                return
            connector = "└─ " if is_last else "├─ "
            dur = f" ({node.duration_ms:.0f}ms)" if node.duration_ms is not None else ""
            status_icon = {"ok": "✓", "error": "✗", "unset": "·"}.get(node.status, "·")
            line = f"{prefix}{connector}{status_icon} {node.label}{dur}"
            lines.append(line[:width])
            child_list = children.get(node_id, [])
            extension = "   " if is_last else "│  "
            for i, child_id in enumerate(child_list):
                walk(child_id, prefix + extension, i == len(child_list) - 1)

        for i, root_id in enumerate(roots):
            root = graph.nodes.get(root_id)
            if root is None:
                continue
            dur = f" ({root.duration_ms:.0f}ms)" if root.duration_ms is not None else ""
            status_icon = {"ok": "✓", "error": "✗", "unset": "·"}.get(root.status, "·")
            lines.append(f"{status_icon} {root.label}{dur}")
            child_list = children.get(root_id, [])
            for j, child_id in enumerate(child_list):
                walk(child_id, "", j == len(child_list) - 1)
            if i < len(roots) - 1:
                lines.append("")

        return "\n".join(lines)


class HTMLRenderer:
    """Renders an ExecutionGraph as a self-contained HTML page using Mermaid JS."""

    def render(self, graph: ExecutionGraph) -> str:
        mermaid_src = MermaidRenderer().render(graph)
        escaped = mermaid_src.replace("`", "\\`")
        return textwrap.dedent(f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
              <meta charset="UTF-8">
              <meta name="viewport" content="width=device-width, initial-scale=1.0">
              <title>Replay Execution Graph</title>
              <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
              <style>
                body {{ font-family: system-ui, sans-serif; margin: 2rem; background: #f8f9fa; }}
                h1 {{ color: #333; }}
                .mermaid {{ background: white; padding: 1.5rem; border-radius: 8px;
                            box-shadow: 0 1px 4px rgba(0,0,0,.1); }}
              </style>
            </head>
            <body>
              <h1>Replay Execution Graph</h1>
              <div class="mermaid">
            {mermaid_src}
              </div>
              <script>mermaid.initialize({{ startOnLoad: true, theme: 'default' }});</script>
            </body>
            </html>
        """).strip()

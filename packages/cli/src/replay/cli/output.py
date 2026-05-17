"""Rich-based output renderers for CLI commands."""

from __future__ import annotations

import json
from typing import Any

from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from replay.core.models import Trace
from replay.core.replay_models import ReplayResult, SpanDiff

console = Console()


def render_trace_table(traces: list[Trace], as_json: bool = False) -> None:
    if as_json:
        data = [
            {
                "id": t.id,
                "root_span": t.root_span_id,
                "service": t.metadata.service_name,
                "spans": len(t.spans),
                "duration_ms": t.duration_ms,
                "created_at": t.created_at.isoformat(),
            }
            for t in traces
        ]
        console.print_json(json.dumps(data))
        return

    if not traces:
        console.print("[dim]No traces found.[/dim]")
        return

    table = Table(title="Traces", show_lines=True)
    table.add_column("ID", style="cyan", max_width=20)
    table.add_column("Service", style="green")
    table.add_column("Spans", justify="right")
    table.add_column("Duration (ms)", justify="right")
    table.add_column("Created At", style="dim")

    for trace in traces:
        duration = f"{trace.duration_ms:.1f}" if trace.duration_ms is not None else "—"
        table.add_row(
            trace.id[:16] + "…",
            trace.metadata.service_name,
            str(len(trace.spans)),
            duration,
            trace.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        )
    console.print(table)


def render_span_tree(trace: Trace) -> None:
    console.print(f"\n[bold]Trace:[/bold] {trace.id}")
    console.print(f"[dim]Service:[/dim] {trace.metadata.service_name}")
    console.print(f"[dim]Spans:[/dim] {len(trace.spans)}")
    if trace.duration_ms is not None:
        console.print(f"[dim]Duration:[/dim] {trace.duration_ms:.1f} ms\n")

    root = trace.root_span
    if root is None:
        console.print("[red]No root span found.[/red]")
        return

    tree = Tree(f"[bold cyan]{root.name}[/bold cyan] [dim]({root.id[:8]}…)[/dim]")
    _add_children(tree, trace, root.id)
    console.print(tree)


def _add_children(parent_node: Any, trace: Trace, span_id: str) -> None:
    for child in trace.get_children(span_id):
        status_color = (
            "green"
            if child.status.value == "ok"
            else ("red" if child.status.value == "error" else "dim")
        )
        dur = f"{child.duration_ms:.1f}ms" if child.duration_ms else ""
        short_id = child.id[:8]
        label = (
            f"[{status_color}]{child.name}[/{status_color}]"
            f" [dim]({short_id}…) {dur}[/dim]"
        )
        node = parent_node.add(label)
        _add_children(node, trace, child.id)


def render_replay_result(result: ReplayResult) -> None:
    status = (
        "[bold green]DETERMINISTIC[/bold green]"
        if result.deterministic
        else "[bold red]NON-DETERMINISTIC[/bold red]"
    )
    console.print(f"\n[bold]Replay:[/bold] {result.replay_id}")
    console.print(f"[bold]Result:[/bold] {status}")
    console.print(f"[dim]Steps executed:[/dim] {result.steps_executed}")
    if result.duration_ms is not None:
        console.print(f"[dim]Duration:[/dim] {result.duration_ms:.1f} ms")

    if result.diffs:
        render_diff_table(result.diffs)


def render_diff_table(diffs: list[SpanDiff], as_json: bool = False) -> None:
    if as_json:
        console.print_json(json.dumps([d.model_dump(mode="json") for d in diffs]))
        return

    if not diffs:
        console.print("[green]No differences detected.[/green]")
        return

    table = Table(title="Replay Diffs", show_lines=True)
    table.add_column("Kind", style="bold")
    table.add_column("Span")
    table.add_column("Field")
    table.add_column("Original")
    table.add_column("Replayed")

    for diff in diffs:
        kind_color = {"added": "green", "removed": "red", "modified": "yellow"}.get(
            diff.kind.value, "white"
        )
        table.add_row(
            f"[{kind_color}]{diff.kind.value.upper()}[/{kind_color}]",
            diff.span_name or diff.span_id[:8],
            diff.field or "—",
            str(diff.original_value) if diff.original_value is not None else "—",
            str(diff.replayed_value) if diff.replayed_value is not None else "—",
        )
    console.print(table)

"""CLI commands: replay replay run | diff | timeline."""

from __future__ import annotations

import asyncio

import typer

from replay.cli.config import resolve_db_path
from replay.cli.output import console, render_diff_table, render_replay_result
from replay.core.replay_models import ReplayConfig
from replay.replay_engine.engine import ReplayEngine
from replay.replay_engine.timeline import ReplayTimeline
from replay.storage.sqlite import SQLiteBackend

app = typer.Typer(help="Replay stored traces deterministically.")


@app.command("run")
def replay_run(
    trace_id: str = typer.Argument(help="Trace ID to replay."),
    steps: int | None = typer.Option(
        None, "--steps", "-n", help="Limit replay to N steps."
    ),
    mock: bool = typer.Option(
        False, "--mock", is_flag=True, help="Intercept external calls."
    ),
    checkpoints: bool = typer.Option(
        False, "--checkpoints", is_flag=True, help="Capture checkpoints."
    ),
    db: str | None = typer.Option(None, "--db"),
) -> None:
    """Replay a trace and report determinism."""
    db_path = resolve_db_path(db)

    async def _run() -> None:
        async with SQLiteBackend(db_path) as backend:
            engine = ReplayEngine(backend)
            cfg = ReplayConfig(
                max_steps=steps,
                mock_external_calls=mock,
                capture_checkpoints=checkpoints,
            )
            result = await engine.replay(trace_id, config=cfg)
            if result.error:
                typer.echo(f"Error: {result.error}", err=True)
                raise typer.Exit(1)
            render_replay_result(result)

    asyncio.run(_run())


@app.command("diff")
def replay_diff(
    trace_id_1: str = typer.Argument(help="First trace ID."),
    trace_id_2: str = typer.Argument(help="Second trace ID."),
    db: str | None = typer.Option(None, "--db"),
    as_json: bool = typer.Option(False, "--json", is_flag=True),
) -> None:
    """Diff two stored traces and show structural differences."""
    from replay.replay_engine.differ import ReplayDiffer

    db_path = resolve_db_path(db)

    async def _run() -> None:
        async with SQLiteBackend(db_path) as backend:
            t1 = await backend.get_trace(trace_id_1)
            t2 = await backend.get_trace(trace_id_2)
            if t1 is None:
                typer.echo(f"Error: trace {trace_id_1!r} not found.", err=True)
                raise typer.Exit(1)
            if t2 is None:
                typer.echo(f"Error: trace {trace_id_2!r} not found.", err=True)
                raise typer.Exit(1)
            diffs = ReplayDiffer().diff(t1, t2)
            render_diff_table(diffs, as_json=as_json)

    asyncio.run(_run())


@app.command("timeline")
def replay_timeline(
    trace_id: str = typer.Argument(help="Trace ID to render as timeline."),
    db: str | None = typer.Option(None, "--db"),
) -> None:
    """Show a step-ordered timeline of a trace's spans."""
    db_path = resolve_db_path(db)

    async def _run() -> None:
        async with SQLiteBackend(db_path) as backend:
            trace = await backend.get_trace(trace_id)
            if trace is None:
                typer.echo(f"Error: trace {trace_id!r} not found.", err=True)
                raise typer.Exit(1)
            timeline = ReplayTimeline(trace)
            console.print(f"\n[bold]Timeline for trace:[/bold] {trace_id[:16]}…\n")
            for step in timeline:
                indent = "  " * step.depth
                dur = (
                    f"{step.span.duration_ms:.1f}ms"
                    if step.span.duration_ms
                    else "open"
                )
                console.print(
                    f"{indent}[cyan]{step.index:3d}[/cyan] {step.span.name}"
                    f" [dim]({step.span.id[:8]}…) {dur}[/dim]"
                )

    asyncio.run(_run())

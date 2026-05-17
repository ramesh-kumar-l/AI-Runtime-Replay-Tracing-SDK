"""CLI commands: replay trace list | inspect."""

from __future__ import annotations

import asyncio

import typer

from replay.cli.config import resolve_db_path
from replay.cli.output import render_span_tree, render_trace_table
from replay.storage.sqlite import SQLiteBackend

app = typer.Typer(help="Inspect and list stored traces.")


@app.command("list")
def trace_list(
    limit: int = typer.Option(
        20, "--limit", "-n", help="Maximum number of traces to show."
    ),
    offset: int = typer.Option(0, "--offset", help="Pagination offset."),
    service: str | None = typer.Option(
        None, "--service", "-s", help="Filter by service name."
    ),
    db: str | None = typer.Option(None, "--db", help="Path to the replay.db file."),
    as_json: bool = typer.Option(False, "--json", is_flag=True, help="Output as JSON."),
) -> None:
    """List stored traces, newest first."""
    db_path = resolve_db_path(db)

    async def _run() -> None:
        async with SQLiteBackend(db_path) as backend:
            traces = await backend.list_traces(
                limit=limit, offset=offset, service_name=service
            )
            render_trace_table(traces, as_json=as_json)

    asyncio.run(_run())


@app.command("inspect")
def trace_inspect(
    trace_id: str = typer.Argument(help="The trace ID to inspect."),
    db: str | None = typer.Option(None, "--db", help="Path to the replay.db file."),
) -> None:
    """Show the full span tree for a trace."""
    db_path = resolve_db_path(db)

    async def _run() -> None:
        async with SQLiteBackend(db_path) as backend:
            trace = await backend.get_trace(trace_id)
            if trace is None:
                typer.echo(f"Error: trace {trace_id!r} not found.", err=True)
                raise typer.Exit(1)
            render_span_tree(trace)

    asyncio.run(_run())

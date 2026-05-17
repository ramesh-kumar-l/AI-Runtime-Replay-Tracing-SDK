"""replay CLI — entry point."""

from __future__ import annotations

import typer

from replay.cli.commands.memory import app as memory_app
from replay.cli.commands.replay import app as replay_app
from replay.cli.commands.trace import app as trace_app

app = typer.Typer(
    name="replay",
    help=(
        "AI Runtime Replay + Tracing SDK\n\n"
        "Inspect traces, replay executions deterministically, and manage repository "
        "cognition via the memory-bank."
    ),
    no_args_is_help=True,
    rich_markup_mode="rich",
)

app.add_typer(trace_app, name="trace")
app.add_typer(replay_app, name="replay")
app.add_typer(memory_app, name="memory")


@app.command("version")
def show_version() -> None:
    """Show the installed SDK version."""
    from replay.sdk import __version__

    typer.echo(f"replay-sdk {__version__}")


if __name__ == "__main__":
    app()

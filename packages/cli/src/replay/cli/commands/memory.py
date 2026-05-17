"""CLI commands: replay memory init | sync | doctor."""

from __future__ import annotations

import typer

app = typer.Typer(help="Manage the repository memory-bank cognition infrastructure.")


@app.command("init")
def memory_init(
    path: str = typer.Option("memory-bank", "--path", "-p", help="Path to initialize."),
    force: bool = typer.Option(
        False, "--force", is_flag=True, help="Overwrite existing files."
    ),
) -> None:
    """Initialize the memory-bank directory structure."""
    from replay.memory_bank.init import init_memory_bank

    init_memory_bank(path, force=force)


@app.command("sync")
def memory_sync(
    path: str = typer.Option("memory-bank", "--path", "-p"),
) -> None:
    """Sync memory-bank with the current repository state."""
    from replay.memory_bank.sync import sync_memory_bank

    sync_memory_bank(path)


@app.command("doctor")
def memory_doctor(
    path: str = typer.Option("memory-bank", "--path", "-p"),
) -> None:
    """Validate memory-bank integrity and report issues."""
    from replay.memory_bank.doctor import doctor_memory_bank

    doctor_memory_bank(path)

"""memory sync — synchronize memory-bank with repository state.

This is a V2 feature. The V1 scaffold detects structural changes and
reports them for human review. Automated sync (git-based) is planned for V2.
"""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

console = Console()


def sync_memory_bank(path: str) -> None:
    """Detect repository changes and report what the memory-bank may need to update."""
    root = Path(path)

    if not root.exists():
        console.print(
            f"[red]ERROR:[/red] {root} does not exist. Run 'replay memory init' first."
        )
        raise SystemExit(1)

    console.print("[yellow]memory sync[/yellow] (V1 — manual review mode)")
    console.print()
    console.print("Automated sync is a planned V2 feature.")
    console.print("For now, review the following and update manually:\n")
    console.print(
        "  [bold]active-context/current-focus.md[/bold]  — what are you building?"
    )
    console.print("  [bold]active-context/open-problems.md[/bold]  — what is blocked?")
    console.print("  [bold]active-context/next-actions.md[/bold]   — what comes next?")
    console.print("  [bold]packages/registry.md[/bold]             — any new packages?")
    console.print("  [bold]decisions/[/bold]                        — new ADRs needed?")
    console.print()
    console.print("Run [bold]replay memory doctor[/bold] to validate structure.")

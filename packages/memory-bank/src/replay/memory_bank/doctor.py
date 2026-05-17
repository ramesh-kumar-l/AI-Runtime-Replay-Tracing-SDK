"""memory doctor — validate memory-bank integrity."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

console = Console()

REQUIRED_FILES = [
    "README.md",
    "active-context/current-focus.md",
    "active-context/open-problems.md",
    "active-context/next-actions.md",
    "architecture/overview.md",
    "packages/registry.md",
    "decisions/ADR-001-python-first.md",
]

REQUIRED_DIRS = [
    "architecture",
    "decisions",
    "domains",
    "features",
    "packages",
    "roadmap",
    "standards",
    "active-context",
    "historical-context",
]


def doctor_memory_bank(path: str) -> None:
    """Validate memory-bank structure and report issues."""
    root = Path(path)
    issues: list[str] = []

    if not root.exists():
        console.print(f"[red]ERROR:[/red] memory-bank directory not found: {root}")
        console.print("Run [bold]replay memory init[/bold] to create it.")
        raise SystemExit(1)

    for req_dir in REQUIRED_DIRS:
        if not (root / req_dir).is_dir():
            issues.append(f"Missing directory: {req_dir}/")

    for req_file in REQUIRED_FILES:
        if not (root / req_file).exists():
            issues.append(f"Missing file: {req_file}")

    # Check active-context files are non-empty
    for context_file in ["current-focus.md", "open-problems.md", "next-actions.md"]:
        p = root / "active-context" / context_file
        if p.exists() and p.stat().st_size < 10:
            issues.append(f"File appears empty: active-context/{context_file}")

    if issues:
        console.print(
            f"[yellow]memory-bank doctor:[/yellow] {len(issues)} issue(s) found\n"
        )
        for issue in issues:
            console.print(f"  [red]✗[/red] {issue}")
        raise SystemExit(1)
    else:
        total_files = sum(1 for _ in root.rglob("*.md"))
        console.print(
            f"[green]memory-bank doctor:[/green] healthy ({total_files} markdown files)"
        )

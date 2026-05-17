# ruff: noqa: E501
"""memory init — scaffold the memory-bank directory tree."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

console = Console()

DIRECTORY_STRUCTURE = [
    "architecture",
    "decisions",
    "domains",
    "features",
    "packages",
    "roadmap",
    "research",
    "standards",
    "workflows",
    "operations",
    "security",
    "testing",
    "performance",
    "release-notes",
    "active-context",
    "historical-context",
]

STARTER_FILES: dict[str, str] = {
    "README.md": "# Memory Bank\n\nPersistent repository cognition infrastructure.\n\nSee subdirectories for architecture, decisions, roadmap, and active context.\n",    "architecture/overview.md": "# Architecture Overview\n\n## System Components\n\nSee `packages/registry.md` for the full package registry.\n\n## Data Flow\n\nSee `architecture/data-flow.md`.\n",    "architecture/data-flow.md": "# Data Flow\n\n```\nUser Code → SDK (decorators) → Tracer → BatchSpanProcessor → StorageExporter → SQLiteBackend\n                                                                  ↓\n                                                    ReplayEngine (on demand)\n```\n",    "decisions/ADR-001-python-first.md": """# ADR-001: Python as Primary Language

## Status: Accepted

## Context
The platform targets AI/LLM developers. Python is the dominant language in this ecosystem.

## Decision
Python 3.11+ is the primary implementation language. TypeScript and Go are planned for future packages.

## Consequences
- Excellent ecosystem fit (Pydantic, FastAPI, OpenTelemetry Python)
- Async-first with asyncio
- uv workspaces for monorepo management
""",
    "decisions/ADR-002-uv-workspaces.md": """# ADR-002: uv Workspaces for Monorepo

## Status: Accepted

## Context
Need a fast, modern Python package manager that supports monorepo workspace builds.

## Decision
Use uv (0.9+) with workspace members declared in root pyproject.toml.

## Consequences
- Fast installs and dependency resolution
- Clean workspace dependency linking (no pip install -e hacks)
- Each package independently publishable to PyPI
""",
    "decisions/ADR-003-pydantic-v2-schemas.md": """# ADR-003: Pydantic v2 for All Schemas

## Status: Accepted

## Context
Need strongly typed, validated, serializable data models across all packages.

## Decision
All data models use Pydantic v2 BaseModel with strict validation.

## Consequences
- Full JSON round-trip support
- Runtime validation catches bad data early
- Zero runtime dependencies for replay.core beyond pydantic
""",
    "decisions/ADR-004-sqlite-primary-storage.md": """# ADR-004: SQLite as Primary Local Storage

## Status: Accepted

## Context
Need a local storage backend with zero infrastructure requirements for V1.

## Decision
SQLite via aiosqlite with WAL mode. Abstracted behind StorageBackend ABC.

## Consequences
- Zero-setup local development
- WAL mode allows concurrent reads while writing
- Future: swap to PostgreSQL or ClickHouse via the same ABC
""",
    "decisions/ADR-005-otel-compatibility.md": """# ADR-005: OpenTelemetry Compatibility

## Status: Accepted

## Context
Many AI teams already use OTel instrumentation. The SDK must interoperate.

## Decision
The tracing layer mirrors the OTel SpanProcessor contract. An optional replay-otel bridge package converts OTel spans to replay.core.Span.

## Consequences
- No vendor lock-in — teams can use OTel tooling alongside Replay
- The bridge is optional (no OTel dependency in core packages)
""",
    "packages/registry.md": """# Package Registry

| Package | Version | Purpose |
|---------|---------|---------|
| replay-core | 0.1.0 | Core types, schemas, exceptions |
| replay-storage | 0.1.0 | Storage backends (SQLite) |
| replay-tracing | 0.1.0 | Tracer, spans, processors |
| replay-sdk | 0.1.0 | User-facing SDK + decorators |
| replay-replay-engine | 0.1.0 | Deterministic replay |
| replay-cli | 0.1.0 | CLI (Typer + Rich) |
| replay-otel | 0.1.0 | OTel bridge |
| replay-security | 0.1.0 | PII masking, secret redaction |
| replay-testing | 0.1.0 | Test fixtures + factories |
| replay-memory-bank | 0.1.0 | Memory-bank CLI commands |
""",
    "roadmap/v1.md": """# V1 Roadmap: Replay + Trace SDK

**Goal:** Production-ready local trace capture + deterministic replay.

## Features
- [x] replay.core — types, schemas
- [x] replay.storage — SQLite backend
- [x] replay.tracing — tracer, batch processor
- [x] replay.sdk — decorators, trace_prompt, trace_tool
- [x] replay.replay-engine — deterministic replay, diff
- [x] replay.cli — trace list/inspect, replay run/diff/timeline
- [x] apps/api-server — FastAPI CRUD + replay endpoint
- [ ] PyPI publish pipeline
- [ ] Full documentation site
""",
    "roadmap/v2.md": """# V2 Roadmap: AI Observability Platform

**Goal:** Multi-agent tracing, workflow visualization, distributed tracing.

## Planned Features
- Multi-agent trace correlation
- Execution graph visualization (replay.visualizer)
- Distributed trace propagation across services
- Observability dashboards (Grafana integration)
- Runtime analytics and failure analysis
- ClickHouse backend for high-volume analytics
""",
    "roadmap/v3.md": """# V3 Roadmap: Runtime Governance Infrastructure

**Goal:** Policy enforcement, semantic security, compliance logging.

## Planned Features
- replay.runtime-policy — policy engine
- Prompt injection detection
- Compliance audit trails
- Replay-based evaluation (replay.evals)
- Runtime execution boundaries
- PII-aware storage with encryption-at-rest
""",
    "roadmap/v4.md": """# V4 Roadmap: Trusted Runtime Layer for Autonomous Systems

**Goal:** Foundational infrastructure for autonomous AI runtime governance.

## Planned Features
- Autonomous agent runtime monitoring
- Cross-agent policy enforcement
- Semantic execution topology
- AGI runtime safety hooks
- Ecosystem partnerships (OTel, Langchain, CrewAI, etc.)
""",
    "standards/engineering.md": """# Engineering Standards

## Code Quality
- Python 3.11+ only
- ruff for linting + formatting (replaces black/isort/flake8)
- mypy strict mode
- pytest + pytest-asyncio for all tests
- No circular imports (enforced by dependency graph)

## Package Conventions
- All packages use `src/` layout
- All packages include `py.typed` (PEP 561)
- All public APIs documented with type annotations
- Tests in `tests/` directory per package

## Versioning
- Semantic versioning (MAJOR.MINOR.PATCH)
- Breaking changes increment MAJOR
- All packages version-bumped together for V1

## Git
- Main branch is protected
- PR required for all changes
- CI must pass before merge
""",
    "active-context/current-focus.md": """# Current Focus

**Date:** 2026-05-17

## What We're Building
V1 SDK — core tracing, storage, replay engine, CLI, and API server.

## Status
Initial implementation complete. Testing and CI pipeline next.

## Blockers
None.
""",
    "active-context/open-problems.md": """# Open Problems

## P1: Namespace Package Import Resolution
uv workspace + implicit namespace packages must be verified with `uv sync && uv run pytest`.

## P2: BatchSpanProcessor in Sync Contexts
The BatchSpanProcessor requires an asyncio event loop. Sync callers need a `asyncio.run()` wrapper pattern.

## P3: OTel Bridge Testing
replay-otel tests require opentelemetry-sdk. Should be optional in CI.
""",
    "active-context/next-actions.md": """# Next Actions

1. [ ] Run `uv sync` to verify workspace resolution
2. [ ] Run `uv run pytest packages/ apps/ tests/ -v` — target: all green
3. [ ] Run `uv run ruff check .` — target: zero errors
4. [ ] Run `uv run mypy packages/ apps/` — target: zero errors
5. [ ] Write PyPI publish workflow
6. [ ] Write documentation site (MkDocs)
7. [ ] Add replay.evals package (V2)
""",
}


def init_memory_bank(path: str, force: bool = False) -> None:
    """Scaffold the memory-bank directory tree with starter files."""
    root = Path(path)

    for subdir in DIRECTORY_STRUCTURE:
        (root / subdir).mkdir(parents=True, exist_ok=True)

    created = 0
    skipped = 0
    for rel_path, content in STARTER_FILES.items():
        target = root / rel_path
        if target.exists() and not force:
            skipped += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created += 1

    console.print(f"[green]memory-bank initialized[/green] at {root}")
    console.print(f"  Created: {created} files")
    if skipped:
        console.print(f"  Skipped: {skipped} existing files (use --force to overwrite)")

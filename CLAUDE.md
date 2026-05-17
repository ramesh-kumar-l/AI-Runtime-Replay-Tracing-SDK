# AI Runtime Replay + Tracing SDK

## Quick Orientation

| | |
|---|---|
| **Language** | Python 3.11+ |
| **Package manager** | uv (workspaces) |
| **Namespace** | `replay.*` (all packages) |
| **Architecture** | Monorepo — see `packages/`, `apps/` |
| **Memory bank** | `memory-bank/` — architecture, decisions, roadmap |

## Key Commands

```bash
# Install all workspace packages
uv sync

# Run all tests
uv run pytest packages/ apps/ tests/ -v

# Lint + format check
uv run ruff check . && uv run ruff format --check .

# Type check
uv run mypy packages/ apps/

# CLI
uv run replay --help
uv run replay trace list
uv run replay memory init

# API server (dev)
uv run uvicorn api_server.main:app --reload
```

## Package Map

| Package | PyPI name | Import | Purpose |
|---|---|---|---|
| `packages/core` | `replay-core` | `replay.core` | Types, schemas, exceptions |
| `packages/storage` | `replay-storage` | `replay.storage` | Storage backends (SQLite) |
| `packages/tracing` | `replay-tracing` | `replay.tracing` | Tracer, spans, processors |
| `packages/sdk` | `replay-sdk` | `replay.sdk` | User-facing SDK + decorators |
| `packages/replay-engine` | `replay-replay-engine` | `replay.replay_engine` | Deterministic replay |
| `packages/cli` | `replay-cli` | `replay.cli` | CLI (Typer) |
| `packages/otel` | `replay-otel` | `replay.otel` | OpenTelemetry bridge |
| `packages/security` | `replay-security` | `replay.security` | PII masking, secret redaction |
| `packages/testing` | `replay-testing` | `replay.testing` | Test fixtures + factories |
| `packages/memory-bank` | `replay-memory-bank` | `replay.memory_bank` | Memory-bank CLI commands |
| `apps/api-server` | (not published) | `api_server` | FastAPI trace server |

## Dependency Graph

```
replay.core
  ├── replay.storage
  ├── replay.security
  └── replay.tracing
        └── replay.replay_engine
              └── replay.sdk
                    ├── replay.otel (optional)
                    └── replay.cli ── replay.memory_bank
```

## Architecture Decision Records

See `memory-bank/decisions/` for all ADRs.

## Active Context

See `memory-bank/active-context/current-focus.md` for what is currently being built.

## Conventions

- All IDs: trace_id = 32-char hex (UUID4), span_id = 16-char hex
- Timestamps: always timezone-aware UTC (`datetime` with `tzinfo=timezone.utc`)
- Storage: async-first (`aiosqlite`), WAL mode enabled
- Span propagation: `contextvars.ContextVar` (safe for asyncio + threads)
- No circular imports — dependency graph is strictly acyclic
- Every package has `py.typed` marker (PEP 561)

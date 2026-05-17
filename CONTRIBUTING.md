# Contributing to the Replay SDK

Thank you for your interest in contributing! This guide helps you get started.

## Setup

```bash
git clone https://github.com/ramesh152/AI-Runtime-Replay-Tracing-SDK
cd AI-Runtime-Replay-Tracing-SDK
uv sync
```

## Project Structure

```
packages/   # independently publishable Python packages
apps/       # applications (API server)
examples/   # runnable examples
tests/      # cross-package integration tests
memory-bank/ # repository cognition infrastructure
```

## Development Workflow

1. Create a branch: `git checkout -b feat/your-feature`
2. Make changes
3. Run tests: `uv run pytest packages/ apps/ -v`
4. Run lint: `uv run ruff check . && uv run ruff format .`
5. Run type check: `uv run mypy packages/ apps/`
6. Open a PR

## Code Standards

- **Python 3.11+** — no compatibility shims
- **Type annotations** — all public APIs must be typed
- **No comments** unless the WHY is non-obvious
- **No unnecessary abstractions** — three similar lines > premature abstraction
- **Tests required** for new functionality
- **No breaking API changes** without an ADR

## Adding a New Package

1. Create `packages/<name>/pyproject.toml` following the existing pattern
2. Add source under `packages/<name>/src/replay/<name>/`
3. Add `__init__.py` and `py.typed`
4. Add tests in `packages/<name>/tests/`
5. Register in root `pyproject.toml` workspace members
6. Update `memory-bank/packages/registry.md`

## Commit Messages

Use imperative mood: `Add replay-otel bridge`, `Fix BatchSpanProcessor shutdown race`.

## Architecture Decisions

Significant design decisions require an ADR in `memory-bank/decisions/ADR-NNN-title.md`.

## Questions

Open a GitHub issue with the `question` label.

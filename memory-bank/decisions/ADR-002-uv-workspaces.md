# ADR-002: uv Workspaces for Monorepo

## Status: Accepted

## Context
Need a fast, modern Python package manager that supports monorepo workspace builds.

## Decision
Use uv (0.9+) with workspace members declared in root pyproject.toml.

## Consequences
- Fast installs and dependency resolution
- Clean workspace dependency linking (no pip install -e hacks)
- Each package independently publishable to PyPI

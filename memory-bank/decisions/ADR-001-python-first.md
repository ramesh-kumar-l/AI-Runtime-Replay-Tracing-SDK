# ADR-001: Python as Primary Language

## Status: Accepted

## Context
The platform targets AI/LLM developers. Python is the dominant language in this ecosystem.

## Decision
Python 3.11+ is the primary implementation language. TypeScript and Go are planned for future packages.

## Consequences
- Excellent ecosystem fit (Pydantic, FastAPI, OpenTelemetry Python)
- Async-first with asyncio
- uv workspaces for monorepo management

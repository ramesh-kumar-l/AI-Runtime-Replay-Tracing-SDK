# ADR-003: Pydantic v2 for All Schemas

## Status: Accepted

## Context
Need strongly typed, validated, serializable data models across all packages.

## Decision
All data models use Pydantic v2 BaseModel with strict validation.

## Consequences
- Full JSON round-trip support
- Runtime validation catches bad data early
- Zero runtime dependencies for replay.core beyond pydantic

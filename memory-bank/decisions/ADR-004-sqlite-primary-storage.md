# ADR-004: SQLite as Primary Local Storage

## Status: Accepted

## Context
Need a local storage backend with zero infrastructure requirements for V1.

## Decision
SQLite via aiosqlite with WAL mode. Abstracted behind StorageBackend ABC.

## Consequences
- Zero-setup local development
- WAL mode allows concurrent reads while writing
- Future: swap to PostgreSQL or ClickHouse via the same ABC

# Changelog

All notable changes to this project will be documented here.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)  
Versioning: [Semantic Versioning](https://semver.org/)

---

## [Unreleased]

## [0.1.0] — 2026-05-17

### Added
- `replay-core` — core types, schemas, exceptions (Pydantic v2)
- `replay-storage` — async SQLite backend with WAL mode and migrations
- `replay-tracing` — Tracer, BatchSpanProcessor, ConsoleExporter, W3C propagation
- `replay-sdk` — ReplayClient, `@trace`, `@trace_async`, `trace_prompt`, `trace_tool`, ASGI middleware
- `replay-replay-engine` — deterministic replay engine, differ, timeline, checkpoints
- `replay-cli` — `replay trace list/inspect`, `replay replay run/diff/timeline`, `replay memory init/sync/doctor`
- `replay-otel` — OpenTelemetry bridge (span exporter + converter)
- `replay-security` — SecretMasker with regex patterns for API keys, JWTs, emails, credit cards
- `replay-testing` — pytest fixtures, factories, assertion helpers
- `replay-memory-bank` — repository cognition infrastructure CLI commands
- `apps/api-server` — FastAPI server with CRUD traces/spans and async replay endpoint
- `memory-bank/` — architecture, 5 ADRs, package registry, roadmap V1–V4, active context
- GitHub Actions CI: lint, type check, test matrix (Python 3.11, 3.12), integration tests
- Release workflow with OIDC trusted PyPI publishing

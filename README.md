# AI Runtime Replay + Tracing SDK

> Production-grade runtime observability infrastructure for AI applications, LLM systems, and autonomous agents.

[![CI](https://github.com/ramesh152/AI-Runtime-Replay-Tracing-SDK/actions/workflows/ci.yml/badge.svg)](https://github.com/ramesh152/AI-Runtime-Replay-Tracing-SDK/actions)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)

---

## What Is This?

The Replay SDK is a **runtime tracing + deterministic replay platform** for AI systems. It captures every prompt, tool call, and span during execution, stores them locally, and lets you **replay any execution deterministically** — inspecting differences, debugging failures, and validating behavior.

**V1:** Replay + Trace SDK  
**V2:** AI Observability Platform  
**V3:** Runtime Governance Infrastructure  
**V4:** Trusted Runtime Layer for Autonomous Systems

---

## Quickstart

```bash
# Install
pip install replay-sdk

# Instrument your code
from replay.sdk import ReplayClient, trace

client = ReplayClient.configure(service_name="my-app")

@trace
def my_function(x: int) -> int:
    return x * 2
```

```bash
# Inspect traces via CLI
replay trace list
replay trace inspect <trace-id>
replay replay run <trace-id>
replay replay diff <trace-id-1> <trace-id-2>
```

---

## Installation

```bash
# Core SDK
pip install replay-sdk

# With OpenTelemetry bridge
pip install "replay-sdk[otel]"

# With PII/secret redaction
pip install "replay-sdk[security]"

# Everything
pip install "replay-sdk[all]"
```

---

## Core Concepts

### Tracing

Wrap any function to automatically capture its execution as a span:

```python
from replay.sdk import trace, trace_async, ReplayClient

client = ReplayClient.configure(service_name="agent")

@trace
def process_document(text: str) -> str:
    return text.upper()

@trace_async
async def fetch_data(url: str) -> dict:
    ...
```

### LLM Tracing

Record every prompt and response:

```python
from replay.sdk.llm import trace_prompt

async with trace_prompt("gpt-4", user_message) as ctx:
    response = await openai_client.chat.completions.create(...)
    ctx["response"] = response.choices[0].message.content
    ctx["token_usage"] = response.usage.model_dump()
```

### Tool Call Tracing

Record every tool invocation in your agent:

```python
from replay.sdk.tools import trace_tool

async with trace_tool("web_search", {"query": query}) as ctx:
    results = await search(query)
    ctx["output"] = results
```

### Deterministic Replay

```python
from replay.storage.sqlite import SQLiteBackend
from replay.replay_engine.engine import ReplayEngine

async with SQLiteBackend("replay.db") as backend:
    engine = ReplayEngine(backend)
    result = await engine.replay(trace_id)
    
    print(f"Deterministic: {result.deterministic}")
    for diff in result.diffs:
        print(f"  {diff.kind}: {diff.span_name} / {diff.field}")
```

---

## CLI Reference

```bash
# Traces
replay trace list [--limit N] [--service NAME] [--json]
replay trace inspect <trace-id>

# Replay
replay replay run <trace-id> [--steps N] [--mock] [--checkpoints]
replay replay diff <trace-id-1> <trace-id-2>
replay replay timeline <trace-id>

# Memory Bank (repository cognition)
replay memory init [--path memory-bank]
replay memory sync [--path memory-bank]
replay memory doctor [--path memory-bank]
```

---

## Package Architecture

| Package | Purpose |
|---------|---------|
| `replay-core` | Types, schemas, exceptions (zero heavy deps) |
| `replay-storage` | Storage backends — SQLite (aiosqlite) |
| `replay-tracing` | Tracer, BatchSpanProcessor, OTel-compatible |
| `replay-sdk` | User-facing SDK: decorators, `trace_prompt`, `trace_tool` |
| `replay-replay-engine` | Deterministic replay, diff, timeline |
| `replay-cli` | CLI (Typer + Rich) |
| `replay-otel` | OpenTelemetry bridge (optional) |
| `replay-security` | PII masking, secret redaction (optional) |
| `replay-testing` | pytest fixtures + factories |
| `replay-memory-bank` | Memory-bank CLI commands |

```
replay.core
  └── replay.storage ── replay.security (optional)
        └── replay.tracing
              └── replay.replay_engine
                    └── replay.sdk ── replay.otel (optional)
                          └── replay.cli ── replay.memory_bank
```

---

## Development

```bash
# Clone and install
git clone https://github.com/ramesh152/AI-Runtime-Replay-Tracing-SDK
cd AI-Runtime-Replay-Tracing-SDK
uv sync

# Run tests
uv run pytest packages/ apps/ tests/ -v

# Lint + format
uv run ruff check . && uv run ruff format .

# Type check
uv run mypy packages/ apps/

# Initialize memory-bank
uv run replay memory init
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full contribution guidelines.

---

## Architecture

See [`memory-bank/architecture/overview.md`](memory-bank/architecture/overview.md) for the full architecture overview.

Architecture Decision Records are in [`memory-bank/decisions/`](memory-bank/decisions/).

---

## Roadmap

| Version | Goal |
|---------|------|
| V1 (current) | Replay + Trace SDK |
| V2 | AI Observability Platform |
| V3 | Runtime Governance Infrastructure |
| V4 | Trusted Runtime Layer for Autonomous Systems |

See [`memory-bank/roadmap/`](memory-bank/roadmap/) for detailed roadmap documents.

---

## License

Apache 2.0 — see [LICENSE](LICENSE).

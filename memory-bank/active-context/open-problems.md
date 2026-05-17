# Open Problems

## P1: Namespace Package Import Resolution
uv workspace + implicit namespace packages must be verified with `uv sync && uv run pytest`.

## P2: BatchSpanProcessor in Sync Contexts
The BatchSpanProcessor requires an asyncio event loop. Sync callers need a `asyncio.run()` wrapper pattern.

## P3: OTel Bridge Testing
replay-otel tests require opentelemetry-sdk. Should be optional in CI.

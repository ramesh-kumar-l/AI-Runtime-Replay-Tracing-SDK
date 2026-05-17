"""Replay demo — record a trace then replay it deterministically."""

import asyncio

from replay.replay_engine.engine import ReplayEngine
from replay.sdk import ReplayClient, trace
from replay.storage.sqlite import SQLiteBackend

DB_PATH = "replay_demo.db"


async def record_trace() -> str:
    """Record a simple trace and return the trace ID."""
    async with ReplayClient.configure(
        service_name="replay-demo",
        storage_url=f"sqlite:///{DB_PATH}",
        console_export=True,
    ) as client:
        await client.initialize()

        @trace
        def step_one(x: int) -> int:
            return x * 2

        @trace
        def step_two(x: int) -> int:
            return x + 10

        with client.tracer.start_span("demo-workflow") as root:
            v1 = step_one(5)
            v2 = step_two(v1)
            root.set_attribute("final_value", v2)

        await client.tracer.force_flush()

        async with SQLiteBackend(DB_PATH) as backend:
            traces = await backend.list_traces(limit=1)
            trace_id = traces[0].id
            print(f"\nRecorded trace: {trace_id}")
            return trace_id


async def replay_trace(trace_id: str) -> None:
    """Replay the recorded trace and show the result."""
    print(f"\nReplaying trace: {trace_id}")
    async with SQLiteBackend(DB_PATH) as backend:
        engine = ReplayEngine(backend)
        result = await engine.replay(trace_id)

    print(f"Succeeded:     {result.succeeded}")
    print(f"Deterministic: {result.deterministic}")
    print(f"Steps:         {result.steps_executed}")
    print(f"Diffs:         {len(result.diffs)}")
    if result.duration_ms:
        print(f"Duration:      {result.duration_ms:.1f} ms")


async def main() -> None:
    trace_id = await record_trace()
    await replay_trace(trace_id)
    print(f"\nRun: uv run replay replay timeline {trace_id} --db {DB_PATH}")


if __name__ == "__main__":
    asyncio.run(main())

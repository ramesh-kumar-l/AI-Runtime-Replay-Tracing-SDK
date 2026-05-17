"""Benchmark: SQLite storage read/write performance.

Run with: uv run pytest benchmarks/ --benchmark-only
"""

import asyncio

import pytest

from replay.storage.sqlite import SQLiteBackend
from replay.testing.factories import TraceFactory


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def test_save_trace_throughput(benchmark, tmp_path):
    db_path = str(tmp_path / "bench.db")

    async def _setup():
        backend = SQLiteBackend(db_path)
        await backend.initialize()
        return backend

    backend = asyncio.run(_setup())

    def save():
        trace = TraceFactory.create(span_count=5)
        asyncio.run(backend.save_trace(trace))

    benchmark(save)
    asyncio.run(backend.close())

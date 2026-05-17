import asyncio

import pytest
from typer.testing import CliRunner

from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.storage.sqlite import SQLiteBackend


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def db_with_trace(tmp_path):
    db_path = str(tmp_path / "cli_test.db")

    async def _setup():
        trace_id = generate_trace_id()
        span = Span(
            id=generate_span_id(),
            trace_id=trace_id,
            name="root",
            start_time=utcnow(),
            end_time=utcnow(),
        )
        trace = Trace(
            id=trace_id,
            root_span_id=span.id,
            spans=[span],
            metadata=TraceMetadata(service_name="cli-test"),
        )
        async with SQLiteBackend(db_path) as b:
            await b.save_trace(trace)
        return trace_id

    trace_id = asyncio.run(_setup())
    return db_path, trace_id

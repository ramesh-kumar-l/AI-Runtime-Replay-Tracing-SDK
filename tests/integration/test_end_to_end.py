"""End-to-end integration test: SDK → storage → replay engine → CLI."""

from replay.replay_engine.engine import ReplayEngine
from replay.sdk.client import ReplayClient
from replay.sdk.config import ReplayConfig as SDKConfig
from replay.storage.sqlite import SQLiteBackend


async def test_full_trace_lifecycle(tmp_path) -> None:
    """SDK decorates → storage saves → replay engine replays deterministically."""
    db_path = str(tmp_path / "e2e.db")
    config = SDKConfig(storage_url=f"sqlite:///{db_path}", console_export=False)

    async with ReplayClient(config) as client:
        with client.tracer.start_span("integration-root") as root_span:
            with client.tracer.start_span("integration-child") as child_span:
                child_span.set_attribute("work", "done")
            root_span.set_attribute("total", 2)
        await client.tracer.force_flush()

    async with SQLiteBackend(db_path) as backend:
        traces = await backend.list_traces()
        assert len(traces) >= 1

        trace = traces[0]
        assert len(trace.spans) >= 2

        engine = ReplayEngine(backend)
        result = await engine.replay(trace.id)
        assert result.succeeded, f"Replay failed: {result.error}"
        assert result.steps_executed >= 2
        assert result.deterministic


async def test_prompt_event_persisted(tmp_path) -> None:
    """trace_prompt stores a PromptEvent in the backend."""
    db_path = str(tmp_path / "prompt_e2e.db")
    config = SDKConfig(storage_url=f"sqlite:///{db_path}")

    async with ReplayClient(config) as client:
        from replay.sdk.llm import trace_prompt

        async with trace_prompt("gpt-4", "Hello world", client=client) as ctx:
            ctx["response"] = "Hi!"
            ctx["token_usage"] = {
                "prompt_tokens": 2,
                "completion_tokens": 1,
                "total_tokens": 3,
            }
        await client.tracer.force_flush()

    async with SQLiteBackend(db_path) as backend:
        traces = await backend.list_traces()
        assert traces
        events = await backend.get_events(traces[0].id)
        assert len(events) >= 1
        from replay.core.events import PromptEvent

        assert any(isinstance(e, PromptEvent) for e in events)

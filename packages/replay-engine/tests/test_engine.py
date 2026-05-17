from replay.core.replay_models import ReplayConfig
from replay.replay_engine.engine import ReplayEngine


async def test_replay_unknown_trace_returns_error(backend) -> None:
    engine = ReplayEngine(backend)
    result = await engine.replay("nonexistentid" * 2 + "aa")
    assert not result.succeeded
    assert result.error is not None


async def test_replay_full_success(backend, sample_trace) -> None:
    await backend.save_trace(sample_trace)
    engine = ReplayEngine(backend)
    result = await engine.replay(sample_trace.id)
    assert result.succeeded
    assert result.steps_executed == len(sample_trace.spans)
    assert result.replayed_trace is not None
    assert len(result.replayed_trace.spans) == len(sample_trace.spans)


async def test_replay_deterministic_no_diffs(backend, sample_trace) -> None:
    await backend.save_trace(sample_trace)
    engine = ReplayEngine(backend)
    result = await engine.replay(sample_trace.id)
    assert result.deterministic, f"Unexpected diffs: {result.diffs}"


async def test_replay_step_limit(backend, sample_trace) -> None:
    await backend.save_trace(sample_trace)
    engine = ReplayEngine(backend)
    cfg = ReplayConfig(max_steps=1)
    result = await engine.replay(sample_trace.id, config=cfg)
    assert result.succeeded
    assert result.steps_executed == 1


async def test_replay_with_checkpoints(backend, sample_trace) -> None:
    await backend.save_trace(sample_trace)
    engine = ReplayEngine(backend)
    cfg = ReplayConfig(capture_checkpoints=True)
    result = await engine.replay(sample_trace.id, config=cfg)
    assert len(result.checkpoints) == len(sample_trace.spans)

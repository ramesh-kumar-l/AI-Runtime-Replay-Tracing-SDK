from replay.cli.main import app


def test_replay_run_success(runner, db_with_trace) -> None:
    db_path, trace_id = db_with_trace
    result = runner.invoke(app, ["replay", "run", trace_id, "--db", db_path])
    assert result.exit_code == 0


def test_replay_run_unknown_trace(runner, tmp_path) -> None:
    db = str(tmp_path / "empty.db")
    result = runner.invoke(app, ["replay", "run", "unknown" * 4 + "aa", "--db", db])
    assert result.exit_code == 1


def test_replay_timeline(runner, db_with_trace) -> None:
    db_path, trace_id = db_with_trace
    result = runner.invoke(app, ["replay", "timeline", trace_id, "--db", db_path])
    assert result.exit_code == 0
    assert "Timeline" in result.output

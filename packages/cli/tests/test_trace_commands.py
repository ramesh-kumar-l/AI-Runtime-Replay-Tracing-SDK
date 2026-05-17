from replay.cli.main import app


def test_trace_list_empty_db(runner, tmp_path) -> None:
    db = str(tmp_path / "empty.db")
    result = runner.invoke(app, ["trace", "list", "--db", db])
    assert result.exit_code == 0
    assert "No traces found" in result.output


def test_trace_list_with_data(runner, db_with_trace) -> None:
    db_path, _ = db_with_trace
    result = runner.invoke(app, ["trace", "list", "--db", db_path])
    assert result.exit_code == 0
    assert "cli-test" in result.output


def test_trace_list_json_output(runner, db_with_trace) -> None:
    import json

    db_path, _ = db_with_trace
    result = runner.invoke(app, ["trace", "list", "--db", db_path, "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert isinstance(data, list)
    assert len(data) == 1


def test_trace_inspect_found(runner, db_with_trace) -> None:
    db_path, trace_id = db_with_trace
    result = runner.invoke(app, ["trace", "inspect", trace_id, "--db", db_path])
    assert result.exit_code == 0
    assert trace_id[:8] in result.output


def test_trace_inspect_not_found(runner, tmp_path) -> None:
    db = str(tmp_path / "empty.db")
    result = runner.invoke(app, ["trace", "inspect", "nonexistent" * 3, "--db", db])
    assert result.exit_code == 1

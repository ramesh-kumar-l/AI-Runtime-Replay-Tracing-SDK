import os

from replay.cli.main import app


def test_memory_init_creates_structure(runner, tmp_path) -> None:
    mb_path = str(tmp_path / "mb")
    result = runner.invoke(app, ["memory", "init", "--path", mb_path])
    assert result.exit_code == 0
    assert os.path.isdir(mb_path)
    assert os.path.exists(os.path.join(mb_path, "README.md"))


def test_memory_doctor_healthy(runner, tmp_path) -> None:
    mb_path = str(tmp_path / "mb")
    runner.invoke(app, ["memory", "init", "--path", mb_path])
    result = runner.invoke(app, ["memory", "doctor", "--path", mb_path])
    assert result.exit_code == 0

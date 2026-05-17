from replay.sdk.config import ReplayConfig


def test_defaults() -> None:
    cfg = ReplayConfig()
    assert cfg.service_name == "default"
    assert cfg.enabled is True
    assert cfg.batch_size == 512


def test_env_override(monkeypatch) -> None:
    monkeypatch.setenv("REPLAY_SERVICE_NAME", "my-svc")
    monkeypatch.setenv("REPLAY_STORAGE_URL", "sqlite:///custom.db")
    monkeypatch.setenv("REPLAY_BATCH_SIZE", "128")
    cfg = ReplayConfig()
    assert cfg.service_name == "my-svc"
    assert cfg.storage_url == "sqlite:///custom.db"
    assert cfg.batch_size == 128


def test_disabled_via_env(monkeypatch) -> None:
    monkeypatch.setenv("REPLAY_ENABLED", "0")
    cfg = ReplayConfig()
    assert cfg.enabled is False


def test_db_path_extraction() -> None:
    cfg = ReplayConfig(storage_url="sqlite:///path/to/db.sqlite")
    assert cfg.db_path() == "path/to/db.sqlite"

    cfg2 = ReplayConfig(storage_url="/abs/path/to/db.sqlite")
    assert cfg2.db_path() == "/abs/path/to/db.sqlite"

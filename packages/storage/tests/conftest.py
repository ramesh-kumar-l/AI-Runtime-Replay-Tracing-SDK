import pytest

from replay.storage.sqlite import SQLiteBackend


@pytest.fixture
async def backend(tmp_path):
    db_file = tmp_path / "test_replay.db"
    async with SQLiteBackend(db_file) as b:
        yield b

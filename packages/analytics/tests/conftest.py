import pytest

from replay.storage.sqlite import SQLiteBackend


@pytest.fixture
async def backend(tmp_path):
    b = SQLiteBackend(tmp_path / "test.db")
    await b.initialize()
    yield b
    await b.close()

import pytest

import replay.sdk.client as _client_module
from replay.sdk.client import ReplayClient


@pytest.fixture
async def client(tmp_path):
    cfg_path = str(tmp_path / "test.db")
    from replay.sdk.config import ReplayConfig

    client = ReplayClient(ReplayConfig(storage_url=f"sqlite:///{cfg_path}"))
    async with client:
        _client_module._global_client = client
        yield client
    _client_module._global_client = None

import pytest_asyncio
from api_server.config import ServerConfig
from api_server.main import create_app
from httpx import ASGITransport, AsyncClient

from replay.storage.sqlite import SQLiteBackend


@pytest_asyncio.fixture
async def api_client(tmp_path):
    cfg = ServerConfig(db_path=str(tmp_path / "api_test.db"))
    application = create_app(cfg)
    storage = SQLiteBackend(cfg.db_path)
    await storage.initialize()
    application.state.storage = storage
    async with AsyncClient(
        transport=ASGITransport(app=application), base_url="http://test"
    ) as client:
        yield client
    await storage.close()

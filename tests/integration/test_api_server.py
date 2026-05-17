"""Integration test: API server + storage."""

import pytest
from api_server.config import ServerConfig
from api_server.main import create_app
from httpx import ASGITransport, AsyncClient

from replay.core.utils import generate_span_id, generate_trace_id, utcnow
from replay.storage.sqlite import SQLiteBackend


@pytest.fixture
async def api(tmp_path):
    cfg = ServerConfig(db_path=str(tmp_path / "api_int.db"))
    app = create_app(cfg)
    storage = SQLiteBackend(cfg.db_path)
    await storage.initialize()
    app.state.storage = storage
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
    await storage.close()


def _trace_payload() -> dict:
    trace_id = generate_trace_id()
    span_id = generate_span_id()
    t = utcnow().isoformat()
    return {
        "id": trace_id,
        "root_span_id": span_id,
        "spans": [
            {
                "id": span_id,
                "trace_id": trace_id,
                "name": "root",
                "kind": "internal",
                "start_time": t,
                "end_time": t,
                "status": "ok",
                "attributes": {},
                "events": [],
            }
        ],
        "metadata": {"service_name": "integration-test"},
        "created_at": t,
        "schema_version": "1.0",
    }


async def test_create_list_delete_trace(api) -> None:
    payload = _trace_payload()
    assert (await api.post("/traces", json=payload)).status_code == 201

    resp = await api.get("/traces")
    assert resp.json()["total"] == 1

    assert (await api.delete(f"/traces/{payload['id']}")).status_code == 204
    assert (await api.get("/traces")).json()["total"] == 0


async def test_replay_via_api(api) -> None:
    payload = _trace_payload()
    await api.post("/traces", json=payload)
    resp = await api.post(f"/replay/{payload['id']}", json={})
    assert resp.status_code == 200
    data = resp.json()
    assert data["deterministic"] is True
    assert data["error"] is None

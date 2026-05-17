async def test_health(api_client) -> None:
    resp = await api_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_ready(api_client) -> None:
    resp = await api_client.get("/ready")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"

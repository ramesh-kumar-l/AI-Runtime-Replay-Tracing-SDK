from replay.core.utils import generate_span_id, generate_trace_id, utcnow


def _make_trace_payload() -> dict:
    trace_id = generate_trace_id()
    span_id = generate_span_id()
    t = utcnow()
    return {
        "id": trace_id,
        "root_span_id": span_id,
        "spans": [
            {
                "id": span_id,
                "trace_id": trace_id,
                "name": "root",
                "kind": "internal",
                "start_time": t.isoformat(),
                "end_time": t.isoformat(),
                "status": "ok",
                "attributes": {},
                "events": [],
            }
        ],
        "metadata": {"service_name": "api-test"},
        "created_at": t.isoformat(),
        "schema_version": "1.0",
    }


async def test_create_and_get_trace(api_client) -> None:
    payload = _make_trace_payload()
    resp = await api_client.post("/traces", json=payload)
    assert resp.status_code == 201
    trace_id = resp.json()["id"]

    resp2 = await api_client.get(f"/traces/{trace_id}")
    assert resp2.status_code == 200
    assert resp2.json()["id"] == trace_id


async def test_list_traces(api_client) -> None:
    for _ in range(3):
        await api_client.post("/traces", json=_make_trace_payload())
    resp = await api_client.get("/traces?limit=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3


async def test_get_nonexistent_trace(api_client) -> None:
    resp = await api_client.get(f"/traces/{'a' * 32}")
    assert resp.status_code == 404


async def test_delete_trace(api_client) -> None:
    payload = _make_trace_payload()
    await api_client.post("/traces", json=payload)
    trace_id = payload["id"]

    resp = await api_client.delete(f"/traces/{trace_id}")
    assert resp.status_code == 204

    resp2 = await api_client.get(f"/traces/{trace_id}")
    assert resp2.status_code == 404

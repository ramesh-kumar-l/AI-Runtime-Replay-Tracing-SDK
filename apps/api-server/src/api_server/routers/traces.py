from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from api_server.dependencies import StorageDep
from api_server.schemas import TraceListResponse
from replay.core.models import Trace

router = APIRouter(prefix="/traces", tags=["traces"])


@router.get("", response_model=TraceListResponse)
async def list_traces(
    storage: StorageDep,
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: str | None = Query(None),
) -> TraceListResponse:
    traces = await storage.list_traces(limit=limit, offset=offset, service_name=service)
    total = await storage.count_traces()
    return TraceListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[t.model_dump(mode="json") for t in traces],
    )


@router.get("/{trace_id}")
async def get_trace(trace_id: str, storage: StorageDep) -> dict[str, object]:
    trace = await storage.get_trace(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace {trace_id!r} not found.")
    return trace.model_dump(mode="json")


@router.post("", status_code=201)
async def create_trace(trace: Trace, storage: StorageDep) -> dict[str, str]:
    await storage.save_trace(trace)
    return {"id": trace.id}


@router.delete("/{trace_id}", status_code=204)
async def delete_trace(trace_id: str, storage: StorageDep) -> None:
    deleted = await storage.delete_trace(trace_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Trace {trace_id!r} not found.")

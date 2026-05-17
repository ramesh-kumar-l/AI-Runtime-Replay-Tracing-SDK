from fastapi import APIRouter, HTTPException, Query

from api_server.dependencies import StorageDep

router = APIRouter(prefix="/spans", tags=["spans"])


@router.get("")
async def get_spans(
    storage: StorageDep,
    trace_id: str = Query(..., description="Trace ID to fetch spans for"),
    span_id: str | None = Query(None),
) -> list[dict[str, object]]:
    trace = await storage.get_trace(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace {trace_id!r} not found.")
    spans = trace.spans
    if span_id:
        spans = [s for s in spans if s.id == span_id]
    return [s.model_dump(mode="json") for s in spans]

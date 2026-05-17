from fastapi import APIRouter, HTTPException

from api_server.dependencies import StorageDep
from api_server.schemas import ReplayRequest
from replay.replay_engine.engine import ReplayEngine

router = APIRouter(prefix="/replay", tags=["replay"])


@router.post("/{trace_id}")
async def replay_trace(
    trace_id: str, request: ReplayRequest, storage: StorageDep
) -> dict[str, object]:
    engine = ReplayEngine(storage)
    result = await engine.replay(trace_id, config=request.config)
    if not result.succeeded:
        raise HTTPException(status_code=422, detail=result.error or "Replay failed.")
    return result.model_dump(mode="json")

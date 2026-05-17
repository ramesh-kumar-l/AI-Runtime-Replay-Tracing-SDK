"""API request/response schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from replay.core.replay_models import ReplayConfig


class TraceListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[dict[str, Any]]


class ReplayRequest(BaseModel):
    config: ReplayConfig | None = None


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None

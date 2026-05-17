"""FastAPI dependency injection."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from replay.storage.sqlite import SQLiteBackend


def get_storage(request: Request) -> SQLiteBackend:
    return request.app.state.storage  # type: ignore[no-any-return]


StorageDep = Annotated[SQLiteBackend, Depends(get_storage)]

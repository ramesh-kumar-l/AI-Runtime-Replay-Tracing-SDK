"""CLI configuration — resolves storage URL from env/flags."""

from __future__ import annotations

import os

DEFAULT_DB = "replay.db"


def resolve_db_path(db_path: str | None = None) -> str:
    return (
        db_path
        or os.environ.get("REPLAY_STORAGE_URL", "")
        .replace("sqlite:///", "")
        .replace("sqlite://", "")
        or DEFAULT_DB
    )

"""ReplayConfig — SDK configuration with env-var override support."""

from __future__ import annotations

import os


class ReplayConfig:
    """Configuration for the Replay SDK.

    Values can be set programmatically or via environment variables
    prefixed with ``REPLAY_``.

    Environment variables (all optional):
        ``REPLAY_STORAGE_URL``   — e.g. ``sqlite:///replay.db``
        ``REPLAY_SERVICE_NAME``  — service name tag on all traces
        ``REPLAY_ENABLED``       — set to ``0`` or ``false`` to disable
        ``REPLAY_BATCH_SIZE``    — batch size for the BatchSpanProcessor
        ``REPLAY_EXPORT_TIMEOUT`` — export timeout in ms
    """

    def __init__(
        self,
        storage_url: str | None = None,
        service_name: str | None = None,
        enabled: bool | None = None,
        batch_size: int | None = None,
        export_timeout_ms: int | None = None,
        console_export: bool = False,
    ) -> None:
        self.storage_url: str = storage_url or os.environ.get(
            "REPLAY_STORAGE_URL", "sqlite:///replay.db"
        )
        self.service_name: str = service_name or os.environ.get(
            "REPLAY_SERVICE_NAME", "default"
        )
        _enabled_env = os.environ.get("REPLAY_ENABLED", "1").lower()
        self.enabled: bool = (
            enabled if enabled is not None else _enabled_env not in ("0", "false", "no")
        )
        self.batch_size: int = batch_size or int(
            os.environ.get("REPLAY_BATCH_SIZE", "512")
        )
        self.export_timeout_ms: int = export_timeout_ms or int(
            os.environ.get("REPLAY_EXPORT_TIMEOUT", "5000")
        )
        self.console_export: bool = console_export

    def db_path(self) -> str:
        """Extract the file path from a sqlite:// URL."""
        if self.storage_url.startswith("sqlite:///"):
            return self.storage_url[len("sqlite:///") :]
        if self.storage_url.startswith("sqlite://"):
            return self.storage_url[len("sqlite://") :]
        return self.storage_url

    def __repr__(self) -> str:
        return (
            f"ReplayConfig(storage_url={self.storage_url!r}, "
            f"service_name={self.service_name!r}, enabled={self.enabled})"
        )

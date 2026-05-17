"""ReplayClient — the primary entry point for the Replay SDK."""

from __future__ import annotations

from replay.sdk.config import ReplayConfig
from replay.storage.sqlite import SQLiteBackend
from replay.tracing.batch import BatchSpanProcessor
from replay.tracing.exporters import ConsoleExporter, StorageExporter
from replay.tracing.processor import SpanProcessor
from replay.tracing.tracer import Tracer

_global_client: ReplayClient | None = None


def get_client() -> ReplayClient | None:
    return _global_client


class ReplayClient:
    """Configures and manages the lifecycle of the Replay SDK.

    Typical usage::

        client = ReplayClient.configure(service_name="my-service")

        @client.trace
        def my_function(x):
            return x * 2

    Or as an async context manager::

        async with ReplayClient(config) as client:
            ...
    """

    def __init__(self, config: ReplayConfig | None = None) -> None:
        self.config = config or ReplayConfig()
        self._backend: SQLiteBackend | None = None
        self._tracer: Tracer | None = None
        self._initialized = False

    @classmethod
    def configure(
        cls,
        *,
        service_name: str | None = None,
        storage_url: str | None = None,
        console_export: bool = False,
        config: ReplayConfig | None = None,
    ) -> ReplayClient:
        """Create, configure, and set as the global client. Call once at startup."""
        global _global_client
        cfg = config or ReplayConfig(
            service_name=service_name,
            storage_url=storage_url,
            console_export=console_export,
        )
        client = cls(cfg)
        _global_client = client
        return client

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._backend = SQLiteBackend(self.config.db_path())
        await self._backend.initialize()

        processors: list[SpanProcessor] = []
        if self.config.console_export:
            processors.append(ConsoleExporter())

        storage_exporter = StorageExporter(self._backend)
        processors.append(
            BatchSpanProcessor(
                storage_exporter,
                max_batch_size=self.config.batch_size,
                schedule_delay_ms=self.config.export_timeout_ms,
            )
        )

        self._tracer = Tracer(
            service_name=self.config.service_name,
            processors=processors,
        )
        self._initialized = True

    async def shutdown(self) -> None:
        if self._tracer:
            await self._tracer.shutdown()
        if self._backend:
            await self._backend.close()
        self._initialized = False

    @property
    def tracer(self) -> Tracer:
        if self._tracer is None:
            raise RuntimeError(
                "ReplayClient not initialized. Call 'await client.initialize()' first, "
                "or use 'async with client'."
            )
        return self._tracer

    @property
    def backend(self) -> SQLiteBackend:
        if self._backend is None:
            raise RuntimeError("ReplayClient not initialized.")
        return self._backend

    async def __aenter__(self) -> ReplayClient:
        await self.initialize()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.shutdown()

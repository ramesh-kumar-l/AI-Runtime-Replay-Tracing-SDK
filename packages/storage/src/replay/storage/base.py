from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from replay.core.events import BaseEvent
from replay.core.models import Trace


class StorageBackend(ABC):
    """Abstract interface for trace storage backends.

    All methods are async to support non-blocking I/O regardless of backend.
    Use as an async context manager to ensure proper initialization and cleanup.
    """

    @abstractmethod
    async def initialize(self) -> None:
        """Run startup tasks (e.g. schema migrations, connection pooling)."""

    @abstractmethod
    async def close(self) -> None:
        """Release all resources held by this backend."""

    @abstractmethod
    async def save_trace(self, trace: Trace) -> None:
        """Persist a trace (upsert semantics — safe to call multiple times)."""

    @abstractmethod
    async def get_trace(self, trace_id: str) -> Optional[Trace]:
        """Return a trace by ID, or None if not found."""

    @abstractmethod
    async def list_traces(
        self,
        limit: int = 50,
        offset: int = 0,
        service_name: Optional[str] = None,
    ) -> list[Trace]:
        """Return a paginated list of traces, newest first."""

    @abstractmethod
    async def delete_trace(self, trace_id: str) -> bool:
        """Delete a trace and all associated spans/events. Returns True if deleted."""

    @abstractmethod
    async def count_traces(self) -> int:
        """Return the total number of stored traces."""

    @abstractmethod
    async def save_event(self, event: BaseEvent) -> None:
        """Persist a structured event (PromptEvent, ToolCallEvent, etc.)."""

    @abstractmethod
    async def get_events(
        self,
        trace_id: str,
        span_id: Optional[str] = None,
    ) -> list[BaseEvent]:
        """Return all events for a trace, optionally filtered by span."""

    async def __aenter__(self) -> "StorageBackend":
        await self.initialize()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()

"""BatchSpanProcessor — non-blocking async span flusher."""

from __future__ import annotations

import asyncio
from typing import Optional

from replay.core.models import Span, Trace, TraceMetadata
from replay.core.utils import generate_trace_id
from replay.tracing.processor import SpanProcessor
from replay.tracing.span import LiveSpan


class BatchSpanProcessor(SpanProcessor):
    """Accumulates completed spans and flushes them in batches.

    This keeps the hot path (user code) free of storage I/O by moving
    exports to a background asyncio task.

    Args:
        exporter: The downstream processor that performs the actual export.
        max_batch_size: Flush when this many spans are queued.
        schedule_delay_ms: Also flush on this interval (milliseconds).
    """

    def __init__(
        self,
        exporter: SpanProcessor,
        max_batch_size: int = 512,
        schedule_delay_ms: int = 5000,
    ) -> None:
        self._exporter = exporter
        self._max_batch_size = max_batch_size
        self._schedule_delay_s = schedule_delay_ms / 1000.0
        self._queue: asyncio.Queue[Span] = asyncio.Queue()
        self._flush_task: Optional[asyncio.Task[None]] = None
        self._shutdown = False
        # Start the background flush loop when an event loop is available.
        try:
            loop = asyncio.get_running_loop()
            self._flush_task = loop.create_task(self._flush_loop())
        except RuntimeError:
            pass  # No loop yet; task will be created on first on_end call.

    def on_end(self, span: Span) -> None:
        try:
            self._queue.put_nowait(span)
        except asyncio.QueueFull:
            pass  # Drop rather than block the caller.

        # Ensure the background task is running.
        if self._flush_task is None or self._flush_task.done():
            try:
                loop = asyncio.get_running_loop()
                self._flush_task = loop.create_task(self._flush_loop())
            except RuntimeError:
                pass

        # Flush synchronously if queue is full.
        if self._queue.qsize() >= self._max_batch_size:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._drain())
            except RuntimeError:
                pass

    async def _flush_loop(self) -> None:
        while not self._shutdown:
            await asyncio.sleep(self._schedule_delay_s)
            await self._drain()

    async def _drain(self) -> None:
        batch: list[Span] = []
        while not self._queue.empty():
            try:
                batch.append(self._queue.get_nowait())
            except asyncio.QueueEmpty:
                break
        for span in batch:
            self._exporter.on_end(span)

    async def force_flush(self, timeout_ms: int = 5000) -> bool:
        try:
            await asyncio.wait_for(self._drain(), timeout=timeout_ms / 1000.0)
            return True
        except asyncio.TimeoutError:
            return False

    async def shutdown(self) -> None:
        self._shutdown = True
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
        await self._drain()
        await self._exporter.shutdown()

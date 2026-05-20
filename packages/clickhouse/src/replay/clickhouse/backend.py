"""ClickHouseBackend — high-volume StorageBackend using clickhouse-connect."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

try:
    import clickhouse_connect
    from clickhouse_connect.driver.asyncclient import AsyncClient
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "clickhouse-connect is required for ClickHouseBackend. "
        "Install it with: pip install clickhouse-connect"
    ) from exc

from replay.core.events import BaseEvent
from replay.core.exceptions import StorageError
from replay.core.models import Trace
from replay.storage.base import StorageBackend
from replay.clickhouse.schema import (
    ALL_DDL,
    EVENTS_TABLE,
    SPANS_TABLE,
    TRACES_TABLE,
)
from replay.clickhouse.serialization import (
    event_to_row,
    row_to_event,
    row_to_span,
    row_to_trace,
    span_to_row,
    trace_to_row,
)

if TYPE_CHECKING:
    from replay.analytics.models import TimeRange


class ClickHouseBackend(StorageBackend):
    """StorageBackend implementation backed by ClickHouse.

    Designed for high-volume production workloads where SQLite's write
    throughput is insufficient.  Uses ``clickhouse-connect``'s async client
    (HTTP interface) for all operations.

    Usage::

        backend = ClickHouseBackend(host="clickhouse.internal", database="replay")
        async with backend:
            await backend.save_trace(trace)

    All writes to ``replay_spans`` and ``replay_events`` are batched via
    ClickHouse's native columnar INSERT for efficiency.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8123,
        database: str = "replay",
        user: str = "default",
        password: str = "",
        **kwargs: Any,
    ) -> None:
        self._host = host
        self._port = port
        self._database = database
        self._user = user
        self._password = password
        self._extra: dict[str, Any] = kwargs
        self._client: AsyncClient | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def initialize(self) -> None:
        try:
            self._client = await clickhouse_connect.get_async_client(
                host=self._host,
                port=self._port,
                database=self._database,
                username=self._user,
                password=self._password,
                **self._extra,
            )
            for ddl in ALL_DDL:
                await self._client.command(ddl.strip())
        except Exception as exc:
            raise StorageError(f"ClickHouse initialization failed: {exc}") from exc

    async def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    @property
    def _c(self) -> AsyncClient:
        if self._client is None:
            raise StorageError("ClickHouseBackend is not initialized — call initialize() first")
        return self._client

    # ------------------------------------------------------------------
    # Trace CRUD
    # ------------------------------------------------------------------

    async def save_trace(self, trace: Trace) -> None:
        try:
            t_row = trace_to_row(trace)
            await self._c.insert(
                TRACES_TABLE,
                [list(t_row.values())],
                column_names=list(t_row.keys()),
            )
            if trace.spans:
                span_rows = [span_to_row(s) for s in trace.spans]
                columns = list(span_rows[0].keys())
                data = [list(r.values()) for r in span_rows]
                await self._c.insert(SPANS_TABLE, data, column_names=columns)
        except Exception as exc:
            raise StorageError(f"save_trace failed: {exc}") from exc

    async def get_trace(self, trace_id: str) -> Trace | None:
        try:
            result = await self._c.query(
                f"SELECT * FROM {TRACES_TABLE} FINAL WHERE id = {{trace_id:String}} LIMIT 1",
                parameters={"trace_id": trace_id},
            )
            if not result.result_rows:
                return None
            trace_row = dict(zip(result.column_names, result.result_rows[0]))

            spans_result = await self._c.query(
                f"SELECT * FROM {SPANS_TABLE} WHERE trace_id = {{trace_id:String}}",
                parameters={"trace_id": trace_id},
            )
            span_rows = [
                dict(zip(spans_result.column_names, row))
                for row in spans_result.result_rows
            ]
            return row_to_trace(trace_row, span_rows)
        except Exception as exc:
            raise StorageError(f"get_trace failed: {exc}") from exc

    async def list_traces(
        self,
        limit: int = 50,
        offset: int = 0,
        service_name: str | None = None,
    ) -> list[Trace]:
        try:
            where = ""
            params: dict[str, Any] = {"limit": limit, "offset": offset}
            if service_name:
                where = "WHERE service_name = {svc:String}"
                params["svc"] = service_name

            result = await self._c.query(
                f"SELECT * FROM {TRACES_TABLE} FINAL {where} "
                f"ORDER BY created_at DESC "
                f"LIMIT {{limit:UInt32}} OFFSET {{offset:UInt32}}",
                parameters=params,
            )
            traces = []
            for row in result.result_rows:
                trace_row = dict(zip(result.column_names, row))
                tid = trace_row["id"]
                spans_result = await self._c.query(
                    f"SELECT * FROM {SPANS_TABLE} WHERE trace_id = {{tid:String}}",
                    parameters={"tid": tid},
                )
                span_rows = [
                    dict(zip(spans_result.column_names, r))
                    for r in spans_result.result_rows
                ]
                traces.append(row_to_trace(trace_row, span_rows))
            return traces
        except Exception as exc:
            raise StorageError(f"list_traces failed: {exc}") from exc

    async def delete_trace(self, trace_id: str) -> bool:
        try:
            check = await self._c.query(
                f"SELECT count() FROM {TRACES_TABLE} FINAL WHERE id = {{tid:String}}",
                parameters={"tid": trace_id},
            )
            count = check.result_rows[0][0] if check.result_rows else 0
            if count == 0:
                return False
            await self._c.command(
                f"ALTER TABLE {TRACES_TABLE} DELETE WHERE id = {{tid:String}}",
                parameters={"tid": trace_id},
            )
            await self._c.command(
                f"ALTER TABLE {SPANS_TABLE} DELETE WHERE trace_id = {{tid:String}}",
                parameters={"tid": trace_id},
            )
            await self._c.command(
                f"ALTER TABLE {EVENTS_TABLE} DELETE WHERE trace_id = {{tid:String}}",
                parameters={"tid": trace_id},
            )
            return True
        except Exception as exc:
            raise StorageError(f"delete_trace failed: {exc}") from exc

    async def count_traces(self) -> int:
        try:
            result = await self._c.query(f"SELECT count() FROM {TRACES_TABLE} FINAL")
            return int(result.result_rows[0][0]) if result.result_rows else 0
        except Exception as exc:
            raise StorageError(f"count_traces failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    async def save_event(self, event: BaseEvent) -> None:
        try:
            row = event_to_row(event)
            await self._c.insert(
                EVENTS_TABLE,
                [list(row.values())],
                column_names=list(row.keys()),
            )
        except Exception as exc:
            raise StorageError(f"save_event failed: {exc}") from exc

    async def get_events(
        self,
        trace_id: str,
        span_id: str | None = None,
    ) -> list[BaseEvent]:
        try:
            if span_id:
                result = await self._c.query(
                    f"SELECT * FROM {EVENTS_TABLE} "
                    f"WHERE trace_id = {{tid:String}} AND span_id = {{sid:String}} "
                    f"ORDER BY timestamp",
                    parameters={"tid": trace_id, "sid": span_id},
                )
            else:
                result = await self._c.query(
                    f"SELECT * FROM {EVENTS_TABLE} "
                    f"WHERE trace_id = {{tid:String}} ORDER BY timestamp",
                    parameters={"tid": trace_id},
                )
            return [
                row_to_event(dict(zip(result.column_names, row)))
                for row in result.result_rows
            ]
        except Exception as exc:
            raise StorageError(f"get_events failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Analytics-optimized queries (ClickHouse-native)
    # ------------------------------------------------------------------

    async def span_latency_percentiles(
        self,
        span_name: str,
        time_range: TimeRange,
    ) -> dict[str, float]:
        """Compute p50/p95/p99 using ClickHouse quantile functions (push-down)."""
        try:
            result = await self._c.query(
                f"""
                SELECT
                    quantile(0.50)(duration_ms) AS p50,
                    quantile(0.95)(duration_ms) AS p95,
                    quantile(0.99)(duration_ms) AS p99
                FROM {SPANS_TABLE}
                WHERE name = {{name:String}}
                  AND start_time >= {{start:DateTime64}}
                  AND start_time <= {{end:DateTime64}}
                  AND duration_ms IS NOT NULL
                """,
                parameters={
                    "name": span_name,
                    "start": time_range.start,
                    "end": time_range.end,
                },
            )
            if not result.result_rows or result.result_rows[0][0] is None:
                return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
            row = result.result_rows[0]
            return {
                "p50": float(row[0] or 0.0),
                "p95": float(row[1] or 0.0),
                "p99": float(row[2] or 0.0),
            }
        except Exception as exc:
            raise StorageError(f"span_latency_percentiles failed: {exc}") from exc

    async def error_rate_over_time(
        self,
        interval_minutes: int = 5,
    ) -> list[dict[str, Any]]:
        """Return error rate per time bucket as a time series."""
        try:
            result = await self._c.query(
                f"""
                SELECT
                    toStartOfInterval(start_time, INTERVAL {{interval:UInt32}} MINUTE) AS bucket,
                    countIf(status = 'error') AS errors,
                    count() AS total,
                    if(count() > 0, countIf(status = 'error') / count(), 0) AS error_rate
                FROM {SPANS_TABLE}
                GROUP BY bucket
                ORDER BY bucket
                """,
                parameters={"interval": interval_minutes},
            )
            return [
                {
                    "bucket": row[0],
                    "errors": int(row[1]),
                    "total": int(row[2]),
                    "error_rate": float(row[3]),
                }
                for row in result.result_rows
            ]
        except Exception as exc:
            raise StorageError(f"error_rate_over_time failed: {exc}") from exc

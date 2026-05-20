"""replay.clickhouse — ClickHouse storage backend for the Replay SDK."""

from replay.clickhouse.backend import ClickHouseBackend
from replay.clickhouse.schema import ALL_DDL, EVENTS_TABLE, SPANS_TABLE, TRACES_TABLE

__all__ = [
    "ALL_DDL",
    "ClickHouseBackend",
    "EVENTS_TABLE",
    "SPANS_TABLE",
    "TRACES_TABLE",
]

__version__ = "0.2.0"

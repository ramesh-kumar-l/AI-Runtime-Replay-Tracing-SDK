import secrets
import uuid
from datetime import datetime, timezone


def generate_trace_id() -> str:
    """Return a 32-character lowercase hex trace ID (UUID4 without hyphens)."""
    return uuid.uuid4().hex


def generate_span_id() -> str:
    """Return a 16-character lowercase hex span ID (8 random bytes)."""
    return secrets.token_hex(8)


def utcnow() -> datetime:
    """Return the current UTC datetime with timezone info."""
    return datetime.now(timezone.utc)


def ms_between(start: datetime, end: datetime) -> float:
    """Return elapsed milliseconds between two datetimes."""
    return (end - start).total_seconds() * 1000.0

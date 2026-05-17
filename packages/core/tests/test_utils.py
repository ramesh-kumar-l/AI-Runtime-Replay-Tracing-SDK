import re
from datetime import timezone

import pytest

from replay.core.utils import generate_span_id, generate_trace_id, ms_between, utcnow


def test_generate_trace_id_length() -> None:
    assert len(generate_trace_id()) == 32


def test_generate_trace_id_is_hex() -> None:
    assert re.fullmatch(r"[0-9a-f]{32}", generate_trace_id())


def test_generate_trace_id_unique() -> None:
    ids = {generate_trace_id() for _ in range(1000)}
    assert len(ids) == 1000


def test_generate_span_id_length() -> None:
    assert len(generate_span_id()) == 16


def test_generate_span_id_is_hex() -> None:
    assert re.fullmatch(r"[0-9a-f]{16}", generate_span_id())


def test_generate_span_id_unique() -> None:
    ids = {generate_span_id() for _ in range(1000)}
    assert len(ids) == 1000


def test_utcnow_is_timezone_aware() -> None:
    now = utcnow()
    assert now.tzinfo is not None
    assert now.tzinfo == timezone.utc


def test_ms_between() -> None:
    from datetime import datetime, timedelta
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    end = start + timedelta(milliseconds=1234.5)
    assert abs(ms_between(start, end) - 1234.5) < 0.01

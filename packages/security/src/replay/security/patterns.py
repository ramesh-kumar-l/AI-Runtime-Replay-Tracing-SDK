"""Compiled regex patterns for common secrets and PII."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Pattern:
    name: str
    regex: re.Pattern[str]
    replacement: str


PATTERNS: list[Pattern] = [
    Pattern(
        name="openai_api_key",
        regex=re.compile(r"sk-[A-Za-z0-9]{20,}"),
        replacement="[REDACTED:api_key]",
    ),
    Pattern(
        name="anthropic_api_key",
        regex=re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"),
        replacement="[REDACTED:api_key]",
    ),
    Pattern(
        name="aws_access_key",
        regex=re.compile(r"AKIA[0-9A-Z]{16}"),
        replacement="[REDACTED:aws_key]",
    ),
    Pattern(
        name="jwt_token",
        regex=re.compile(r"eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+"),
        replacement="[REDACTED:jwt]",
    ),
    Pattern(
        name="email",
        regex=re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),
        replacement="[REDACTED:email]",
    ),
    Pattern(
        name="credit_card",
        regex=re.compile(r"\b(?:\d[ \-]?){13,16}\b"),
        replacement="[REDACTED:cc]",
    ),
    Pattern(
        name="bearer_token",
        regex=re.compile(r"Bearer\s+[A-Za-z0-9\-_=.]+", re.IGNORECASE),
        replacement="Bearer [REDACTED:token]",
    ),
    Pattern(
        name="generic_secret",
        regex=re.compile(
            r"(?i)(?:password|secret|token|key|auth)\s*[:=]\s*(?!\[REDACTED)\S+"
        ),
        replacement="[REDACTED:secret]",
    ),
]

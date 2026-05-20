"""W3C Baggage propagation — carries structured key-value metadata across service calls.

Replay-specific keys:
  replay-agent-id      — originating agent identifier
  replay-workflow-id   — workflow correlation identifier
  replay-correlation-id — arbitrary caller-defined correlation token
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote

_KEY_RE = re.compile(r"^[\w\-]+$")
_MAX_ENTRIES = 64
_MAX_TOTAL_LENGTH = 8192


class Baggage:
    """Immutable W3C Baggage container.

    Parses and serializes the ``baggage`` header per the W3C spec:
    https://www.w3.org/TR/baggage/
    """

    AGENT_ID_KEY = "replay-agent-id"
    WORKFLOW_ID_KEY = "replay-workflow-id"
    CORRELATION_ID_KEY = "replay-correlation-id"

    def __init__(self, entries: dict[str, str] | None = None) -> None:
        self._entries: dict[str, str] = dict(entries or {})

    # ------------------------------------------------------------------
    # Factory helpers
    # ------------------------------------------------------------------

    @classmethod
    def empty(cls) -> Baggage:
        return cls()

    @classmethod
    def of(cls, **kwargs: str) -> Baggage:
        return cls(entries=kwargs)

    @classmethod
    def parse(cls, header: str) -> Baggage:
        """Parse a W3C ``baggage`` header value."""
        entries: dict[str, str] = {}
        for part in header.split(","):
            part = part.strip()
            if not part:
                continue
            if "=" not in part:
                continue
            key, _, value = part.partition("=")
            key = key.strip()
            value = value.strip()
            if not key:
                continue
            # strip optional properties (key=value;prop=...)
            value = value.split(";")[0].strip()
            try:
                entries[key] = unquote(value)
            except Exception:
                continue
            if len(entries) >= _MAX_ENTRIES:
                break
        return cls(entries=entries)

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    def get(self, key: str) -> str | None:
        return self._entries.get(key)

    def set(self, key: str, value: str) -> Baggage:
        """Return a new Baggage with the added/replaced entry."""
        new_entries = dict(self._entries)
        new_entries[key] = value
        return Baggage(entries=new_entries)

    def remove(self, key: str) -> Baggage:
        new_entries = {k: v for k, v in self._entries.items() if k != key}
        return Baggage(entries=new_entries)

    def items(self) -> dict[str, str]:
        return dict(self._entries)

    @property
    def is_empty(self) -> bool:
        return not self._entries

    # ------------------------------------------------------------------
    # Replay-specific helpers
    # ------------------------------------------------------------------

    @property
    def agent_id(self) -> str | None:
        return self._entries.get(self.AGENT_ID_KEY)

    @property
    def workflow_id(self) -> str | None:
        return self._entries.get(self.WORKFLOW_ID_KEY)

    @property
    def correlation_id(self) -> str | None:
        return self._entries.get(self.CORRELATION_ID_KEY)

    def with_agent_id(self, agent_id: str) -> Baggage:
        return self.set(self.AGENT_ID_KEY, agent_id)

    def with_workflow_id(self, workflow_id: str) -> Baggage:
        return self.set(self.WORKFLOW_ID_KEY, workflow_id)

    def with_correlation_id(self, correlation_id: str) -> Baggage:
        return self.set(self.CORRELATION_ID_KEY, correlation_id)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def encode(self) -> str:
        """Encode to W3C baggage header value string."""
        parts: list[str] = []
        for key, value in self._entries.items():
            encoded_value = quote(value, safe="!#$&'*+-.^_`|~:/")
            parts.append(f"{key}={encoded_value}")
        return ",".join(parts)

    def inject(self, carrier: dict[str, str]) -> None:
        """Write baggage header into an outgoing carrier dict."""
        if not self._entries:
            return
        encoded = self.encode()
        if len(encoded) <= _MAX_TOTAL_LENGTH:
            carrier["baggage"] = encoded

    @classmethod
    def extract(cls, carrier: dict[str, str]) -> Baggage:
        """Extract baggage from an incoming carrier dict."""
        header = carrier.get("baggage") or carrier.get("Baggage")
        if not header:
            return cls.empty()
        return cls.parse(header)

    def __repr__(self) -> str:
        return f"Baggage({self._entries!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Baggage):
            return NotImplemented
        return self._entries == other._entries

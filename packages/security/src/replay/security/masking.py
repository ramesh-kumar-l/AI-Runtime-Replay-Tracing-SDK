"""SecretMasker — applies compiled regex patterns to sanitize sensitive values."""

from __future__ import annotations

from typing import Any

from replay.security.patterns import PATTERNS, Pattern


class SecretMasker:
    """Scans strings and dicts for secrets/PII and replaces them with redaction markers.

    Usage::

        masker = SecretMasker()
        clean = masker.mask("Authorization: Bearer sk-abc123xyz")
        # → "Authorization: Bearer [REDACTED:token]"
    """

    def __init__(self, extra_patterns: list[Pattern] | None = None) -> None:
        self._patterns = list(PATTERNS) + (extra_patterns or [])

    def mask(self, text: str) -> str:
        for pattern in self._patterns:
            text = pattern.regex.sub(pattern.replacement, text)
        return text

    def mask_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """Recursively mask string values in a dict."""
        result: dict[str, Any] = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = self.mask(value)
            elif isinstance(value, dict):
                result[key] = self.mask_dict(value)
            elif isinstance(value, list):
                result[key] = [
                    self.mask(item) if isinstance(item, str) else item for item in value
                ]
            else:
                result[key] = value
        return result

    def mask_span_attributes(self, attributes: dict[str, Any]) -> dict[str, Any]:
        return self.mask_dict(attributes)

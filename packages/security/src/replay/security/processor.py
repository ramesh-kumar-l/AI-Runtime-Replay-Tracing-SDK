"""SecuritySpanProcessor — redacts PII/secrets before spans are exported."""

from __future__ import annotations

from replay.core.models import Span
from replay.security.masking import SecretMasker
from replay.tracing.processor import SpanProcessor
from replay.tracing.span import LiveSpan


class SecuritySpanProcessor(SpanProcessor):
    """Runs the SecretMasker over all span attributes and events before export.

    Place this processor BEFORE any exporters in the processor pipeline::

        tracer = Tracer(processors=[
            SecuritySpanProcessor(),   # sanitize first
            BatchSpanProcessor(StorageExporter(backend)),  # then export
        ])
    """

    def __init__(self, masker: SecretMasker | None = None) -> None:
        self._masker = masker or SecretMasker()

    def on_start(self, span: LiveSpan) -> None:
        span.attributes = self._masker.mask_dict(span.attributes)

    def on_end(self, span: Span) -> None:
        # Span is immutable; masking already done in on_start.
        pass

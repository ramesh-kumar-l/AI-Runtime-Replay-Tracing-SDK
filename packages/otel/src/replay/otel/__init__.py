"""replay.otel — OpenTelemetry bridge for the Replay SDK."""

from replay.otel.bridge import convert_span
from replay.otel.exporter import ReplaySpanExporter

__all__ = ["ReplaySpanExporter", "convert_span"]

__version__ = "0.1.0"

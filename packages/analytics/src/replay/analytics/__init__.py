"""replay.analytics — runtime analytics and failure analysis for the Replay SDK."""

from replay.analytics.aggregator import TraceAggregator
from replay.analytics.failure import FailureAnalyzer
from replay.analytics.models import (
    AnalyticsReport,
    FailurePattern,
    SpanMetrics,
    TimeRange,
)
from replay.analytics.service import AnalyticsService

__all__ = [
    "AnalyticsReport",
    "AnalyticsService",
    "FailureAnalyzer",
    "FailurePattern",
    "SpanMetrics",
    "TimeRange",
    "TraceAggregator",
]

__version__ = "0.2.0"

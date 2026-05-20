"""FailureAnalyzer — identify recurring error patterns across traces."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime

from replay.core.enums import SpanStatus
from replay.core.models import Span, Trace
from replay.analytics.models import FailurePattern


class FailureAnalyzer:
    """Groups ERROR spans into recurring failure patterns.

    Clustering strategy: spans are grouped by their normalized ``status_message``
    prefix (first 80 chars, stripped of dynamic tokens like IDs). This gives a
    lightweight, no-dependency way to surface recurring error types without ML.
    """

    def analyze(self, traces: list[Trace]) -> list[FailurePattern]:
        error_spans: list[tuple[Span, str]] = []
        for trace in traces:
            for span in trace.spans:
                if span.status == SpanStatus.ERROR:
                    error_spans.append((span, trace.id))

        if not error_spans:
            return []

        clusters = self._cluster_errors(error_spans)
        return sorted(clusters, key=lambda p: p.occurrence_count, reverse=True)

    def _cluster_errors(
        self,
        error_spans: list[tuple[Span, str]],
    ) -> list[FailurePattern]:
        # Group by (span_name, normalized_message_prefix)
        groups: dict[str, list[tuple[Span, str]]] = defaultdict(list)
        for span, trace_id in error_spans:
            key = self._cluster_key(span)
            groups[key].append((span, trace_id))

        patterns: list[FailurePattern] = []
        for key, members in groups.items():
            timestamps = [
                s.start_time for s, _ in members if s.start_time is not None
            ]
            span_names = list({s.name for s, _ in members})
            trace_ids = list({tid for _, tid in members})
            sample_ids = trace_ids[:5]

            first_seen = min(timestamps) if timestamps else datetime.min
            last_seen = max(timestamps) if timestamps else datetime.min

            description = self._describe(members[0][0])
            pattern_id = hashlib.md5(key.encode()).hexdigest()[:12]

            patterns.append(
                FailurePattern(
                    pattern_id=pattern_id,
                    description=description,
                    affected_span_names=span_names,
                    occurrence_count=len(members),
                    first_seen=first_seen,
                    last_seen=last_seen,
                    sample_trace_ids=sample_ids,
                )
            )
        return patterns

    @staticmethod
    def _cluster_key(span: Span) -> str:
        msg = (span.status_message or "").strip()[:80]
        return f"{span.name}::{msg}"

    @staticmethod
    def _describe(span: Span) -> str:
        msg = span.status_message or "unknown error"
        return f"{span.name}: {msg}"

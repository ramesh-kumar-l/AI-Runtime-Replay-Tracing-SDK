"""ReplayDiffer — compares two traces and surfaces structural and attribute diffs."""

from __future__ import annotations

from replay.core.enums import DiffKind
from replay.core.models import Span, Trace
from replay.core.replay_models import SpanDiff


class ReplayDiffer:
    """Produces SpanDiff objects describing what changed between two traces."""

    def diff(self, original: Trace, replayed: Trace) -> list[SpanDiff]:
        orig_by_name = {s.name: s for s in original.spans}
        repl_by_name = {s.name: s for s in replayed.spans}

        diffs: list[SpanDiff] = []

        # Spans present in original but missing from replay
        for name, orig_span in orig_by_name.items():
            if name not in repl_by_name:
                diffs.append(
                    SpanDiff(
                        kind=DiffKind.REMOVED,
                        span_id=orig_span.id,
                        span_name=name,
                    )
                )

        # Spans present in replay but not in original
        for name, repl_span in repl_by_name.items():
            if name not in orig_by_name:
                diffs.append(
                    SpanDiff(
                        kind=DiffKind.ADDED,
                        span_id=repl_span.id,
                        span_name=name,
                    )
                )

        # Spans present in both — compare attributes and status
        for name in orig_by_name.keys() & repl_by_name.keys():
            orig_span = orig_by_name[name]
            repl_span = repl_by_name[name]
            diffs.extend(self._compare_spans(orig_span, repl_span))

        return diffs

    def _compare_spans(self, orig: Span, repl: Span) -> list[SpanDiff]:
        diffs: list[SpanDiff] = []

        if orig.status != repl.status:
            diffs.append(
                SpanDiff(
                    kind=DiffKind.MODIFIED,
                    span_id=orig.id,
                    span_name=orig.name,
                    field="status",
                    original_value=orig.status.value,
                    replayed_value=repl.status.value,
                )
            )

        all_keys = set(orig.attributes) | set(repl.attributes)
        for key in all_keys:
            orig_val = orig.attributes.get(key)
            repl_val = repl.attributes.get(key)
            if orig_val != repl_val:
                diffs.append(
                    SpanDiff(
                        kind=DiffKind.MODIFIED,
                        span_id=orig.id,
                        span_name=orig.name,
                        field=f"attributes.{key}",
                        original_value=orig_val,
                        replayed_value=repl_val,
                    )
                )

        orig_dur = orig.duration_ms
        repl_dur = repl.duration_ms
        if orig_dur is not None and repl_dur is not None:
            if abs(orig_dur - repl_dur) > 100:  # >100ms deviation flagged
                diffs.append(
                    SpanDiff(
                        kind=DiffKind.MODIFIED,
                        span_id=orig.id,
                        span_name=orig.name,
                        field="duration_ms",
                        original_value=round(orig_dur, 2),
                        replayed_value=round(repl_dur, 2),
                    )
                )

        return diffs

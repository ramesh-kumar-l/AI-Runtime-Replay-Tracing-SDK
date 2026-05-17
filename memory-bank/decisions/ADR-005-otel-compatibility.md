# ADR-005: OpenTelemetry Compatibility

## Status: Accepted

## Context
Many AI teams already use OTel instrumentation. The SDK must interoperate.

## Decision
The tracing layer mirrors the OTel SpanProcessor contract. An optional replay-otel bridge package converts OTel spans to replay.core.Span.

## Consequences
- No vendor lock-in — teams can use OTel tooling alongside Replay
- The bridge is optional (no OTel dependency in core packages)

# Package Registry

| Package | Version | Purpose |
|---------|---------|---------|
| replay-core | 0.1.0 | Core types, schemas, exceptions; V2: AgentInfo, WorkflowTrace, AgentRole |
| replay-storage | 0.1.0 | Storage backends (SQLite) |
| replay-tracing | 0.2.0 | Tracer, spans, processors; V2: Baggage, TraceAwareHTTPClient |
| replay-sdk | 0.1.0 | User-facing SDK + decorators; V2: baggage extraction in TraceMiddleware |
| replay-replay-engine | 0.1.0 | Deterministic replay |
| replay-cli | 0.1.0 | CLI (Typer + Rich) |
| replay-otel | 0.1.0 | OTel bridge |
| replay-security | 0.1.0 | PII masking, secret redaction |
| replay-testing | 0.1.0 | Test fixtures + factories |
| replay-memory-bank | 0.1.0 | Memory-bank CLI commands |
| replay-visualizer | 0.2.0 | Execution graph visualization (Mermaid, JSON, ASCII, HTML) |
| replay-analytics | 0.2.0 | Runtime analytics, failure analysis, AnalyticsService |
| replay-metrics | 0.2.0 | Prometheus MetricsCollector (SpanProcessor) + Grafana dashboard JSON |
| replay-clickhouse | 0.2.0 | ClickHouse high-volume storage backend (StorageBackend ABC) |

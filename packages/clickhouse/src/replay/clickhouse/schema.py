"""ClickHouse DDL — table creation statements for the Replay SDK schema."""

TRACES_TABLE = "replay_traces"
SPANS_TABLE = "replay_spans"
EVENTS_TABLE = "replay_events"

CREATE_TRACES = f"""
CREATE TABLE IF NOT EXISTS {TRACES_TABLE}
(
    id             String,
    root_span_id   String,
    service_name   String,
    environment    Nullable(String),
    created_at     DateTime64(3, 'UTC'),
    schema_version String,
    metadata_json  String,
    _version       UInt64 DEFAULT toUnixTimestamp64Milli(now64())
)
ENGINE = ReplacingMergeTree(_version)
PARTITION BY toYYYYMM(created_at)
ORDER BY (id, created_at)
SETTINGS index_granularity = 8192
"""

CREATE_SPANS = f"""
CREATE TABLE IF NOT EXISTS {SPANS_TABLE}
(
    trace_id        String,
    span_id         String,
    parent_span_id  Nullable(String),
    name            String,
    kind            LowCardinality(String),
    status          LowCardinality(String),
    status_message  Nullable(String),
    agent_id        Nullable(String),
    workflow_id     Nullable(String),
    start_time      DateTime64(3, 'UTC'),
    end_time        Nullable(DateTime64(3, 'UTC')),
    duration_ms     Nullable(Float64),
    attributes_json String,
    INDEX idx_trace_id (trace_id) TYPE bloom_filter(0.01) GRANULARITY 1
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(start_time)
ORDER BY (trace_id, start_time)
SETTINGS index_granularity = 8192
"""

CREATE_EVENTS = f"""
CREATE TABLE IF NOT EXISTS {EVENTS_TABLE}
(
    id           String,
    trace_id     String,
    span_id      String,
    event_type   LowCardinality(String),
    timestamp    DateTime64(3, 'UTC'),
    payload_json String
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(timestamp)
ORDER BY (trace_id, timestamp)
SETTINGS index_granularity = 8192
"""

ALL_DDL = [CREATE_TRACES, CREATE_SPANS, CREATE_EVENTS]

from enum import StrEnum


class SpanKind(StrEnum):
    INTERNAL = "internal"
    CLIENT = "client"
    SERVER = "server"
    PRODUCER = "producer"
    CONSUMER = "consumer"


class SpanStatus(StrEnum):
    UNSET = "unset"
    OK = "ok"
    ERROR = "error"


class EventType(StrEnum):
    PROMPT = "prompt"
    TOOL_CALL = "tool_call"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    CHECKPOINT = "checkpoint"
    CUSTOM = "custom"


class ReplayMode(StrEnum):
    FULL = "full"
    PARTIAL = "partial"
    STEP = "step"
    MOCK = "mock"


class DiffKind(StrEnum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"


class AgentRole(StrEnum):
    ORCHESTRATOR = "orchestrator"
    WORKER = "worker"
    EVALUATOR = "evaluator"
    CRITIC = "critic"
    TOOL_EXECUTOR = "tool_executor"


class WorkflowStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

from enum import Enum


class SpanKind(str, Enum):
    INTERNAL = "internal"
    CLIENT = "client"
    SERVER = "server"
    PRODUCER = "producer"
    CONSUMER = "consumer"


class SpanStatus(str, Enum):
    UNSET = "unset"
    OK = "ok"
    ERROR = "error"


class EventType(str, Enum):
    PROMPT = "prompt"
    TOOL_CALL = "tool_call"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    CHECKPOINT = "checkpoint"
    CUSTOM = "custom"


class ReplayMode(str, Enum):
    FULL = "full"
    PARTIAL = "partial"
    STEP = "step"
    MOCK = "mock"


class DiffKind(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"

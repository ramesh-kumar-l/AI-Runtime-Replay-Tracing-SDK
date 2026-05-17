class ReplayError(Exception):
    """Base exception for all Replay SDK errors."""


class TracingError(ReplayError):
    """Raised when a tracing operation fails."""


class StorageError(ReplayError):
    """Raised when a storage operation fails."""


class SchemaVersionError(StorageError):
    """Raised when schema migration fails or versions are incompatible."""


class ReplayExecutionError(ReplayError):
    """Raised when replay execution encounters an unrecoverable error."""


class ConfigurationError(ReplayError):
    """Raised when SDK configuration is missing or invalid."""


class SpanNotFoundError(ReplayError):
    """Raised when a requested span does not exist."""


class TraceNotFoundError(ReplayError):
    """Raised when a requested trace does not exist."""

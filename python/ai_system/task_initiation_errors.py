"""Dependency-free task-initiation error taxonomy.

These exceptions classify expected task-initiation runtime failures across
persistence, kernel orchestration, and adapters.  The module has no dependency
on other ``ai_system`` modules so lower-level components such as SQLite schema
inspection can use the same taxonomy without importing lifecycle machinery.
"""

from __future__ import annotations

__all__ = [
    "TaskInitiationError",
    "KernelNotFoundError",
    "KernelRefusalError",
    "KernelCorruptionError",
    "KernelBusyError",
    "KernelStorageError",
]


class TaskInitiationError(Exception):
    """Base class for expected task-initiation runtime failures."""


class KernelNotFoundError(TaskInitiationError):
    """Requested resource (interaction, Card, etc.) is absent."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class KernelRefusalError(TaskInitiationError):
    """Deterministic non-persisted refusal (expired, conflict, invalid)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class KernelCorruptionError(TaskInitiationError):
    """Persistence is malformed, incompatible, or cross-row inconsistent."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class KernelBusyError(TaskInitiationError):
    """Database remained busy or locked after the configured timeout."""


class KernelStorageError(TaskInitiationError):
    """Permission, I/O, connection, or commit failure."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail

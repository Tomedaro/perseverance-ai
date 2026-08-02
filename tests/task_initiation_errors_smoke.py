"""Smoke checks for the task-initiation error taxonomy and classifications."""

from __future__ import annotations

from ai_system import task_initiation_cli as cli
from ai_system import task_initiation_errors as errors
from ai_system import task_initiation_kernel as kernel
from ai_system import task_initiation_store as store

import task_initiation_test_support as support


def verify(condition: bool, description: str) -> None:
    support.check(description, condition)


print("=== dependency-free taxonomy ===")
verify(errors.TaskInitiationError.__bases__ == (Exception,), "base derives directly from Exception")
for cls in (
    errors.KernelNotFoundError,
    errors.KernelRefusalError,
    errors.KernelCorruptionError,
    errors.KernelBusyError,
    errors.KernelStorageError,
):
    verify(issubclass(cls, errors.TaskInitiationError), f"{cls.__name__} derives from TaskInitiationError")

print("=== preserved payload attributes ===")
not_found = errors.KernelNotFoundError("missing")
refusal = errors.KernelRefusalError("expired")
corruption = errors.KernelCorruptionError("bad row")
busy = errors.KernelBusyError()
storage = errors.KernelStorageError("read-only")
verify(str(not_found) == "missing" and not_found.detail == "missing", "not-found detail is preserved")
verify(str(refusal) == "expired" and refusal.reason == "expired", "refusal reason is preserved")
verify(str(corruption) == "bad row" and corruption.detail == "bad row", "corruption detail is preserved")
verify(str(busy) == "", "busy error keeps empty default message")
verify(str(storage) == "read-only" and storage.detail == "read-only", "storage detail is preserved")

print("=== authoritative runtime identity ===")
for module, label in ((kernel, "kernel"), (store, "store"), (cli, "cli")):
    for name in (
        "KernelBusyError",
        "KernelCorruptionError",
        "KernelNotFoundError",
        "KernelRefusalError",
        "KernelStorageError",
    ):
        verify(getattr(module, name) is getattr(errors, name), f"{label}.{name} uses errors owner")

support.finish("errors_smoke")

"""Dependency-boundary checks for task-initiation implementation modules.

This test protects the first maintainability-refactor slice: shared private
errors, policy types, and policy codecs are owned by ``task_initiation_private``
and must not be imported indirectly through the SQLite store.  Store aliases
remain temporarily for compatibility with existing internal callers.
"""

from __future__ import annotations

import ast
from pathlib import Path

from ai_system import task_initiation_cli as cli
from ai_system import task_initiation_kernel as kernel
from ai_system import task_initiation_private as private
from ai_system import task_initiation_store as store

import task_initiation_test_support as support

check = support.check

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PRIVATE_OWNED_NAMES = frozenset({
    "InteractionPolicy",
    "KernelBusyError",
    "KernelCorruptionError",
    "KernelNotFoundError",
    "KernelRefusalError",
    "KernelStorageError",
    "ValidatedBundle",
    "_interaction_policy_from_json",
    "_interaction_policy_to_json",
})


def _imports_from(path: Path, module: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            imported.update(alias.name for alias in node.names)
    return imported


print("=== direct private ownership ===")
kernel_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_kernel.py"
cli_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_cli.py"

kernel_private = _imports_from(kernel_path, "ai_system.task_initiation_private")
kernel_store = _imports_from(kernel_path, "ai_system.task_initiation_store")
cli_private = _imports_from(cli_path, "ai_system.task_initiation_private")
cli_store = _imports_from(cli_path, "ai_system.task_initiation_store")

check(
    PRIVATE_OWNED_NAMES <= kernel_private,
    "kernel imports all shared private-owned names from task_initiation_private",
)
check(
    PRIVATE_OWNED_NAMES.isdisjoint(kernel_store),
    "kernel does not import private-owned names through task_initiation_store",
)
check(
    {
        "KernelBusyError",
        "KernelCorruptionError",
        "KernelNotFoundError",
        "KernelRefusalError",
        "KernelStorageError",
    } <= cli_private,
    "CLI imports shared error classes from task_initiation_private",
)
check(
    PRIVATE_OWNED_NAMES.isdisjoint(cli_store),
    "CLI does not import private-owned names through task_initiation_store",
)
check(
    cli_store == {"default_state_dir"},
    "CLI imports only the store-owned default_state_dir from task_initiation_store",
)

print("=== runtime identity and compatibility aliases ===")
for name in sorted(PRIVATE_OWNED_NAMES):
    check(
        getattr(kernel, name) is getattr(private, name),
        f"kernel.{name} preserves identity with private owner",
    )
    check(
        getattr(store, name) is getattr(private, name),
        f"store.{name} remains a compatibility alias",
    )

for name in (
    "KernelBusyError",
    "KernelCorruptionError",
    "KernelNotFoundError",
    "KernelRefusalError",
    "KernelStorageError",
):
    check(
        getattr(cli, name) is getattr(private, name),
        f"cli.{name} preserves identity with private owner",
    )

support.finish("dependency_smoke")

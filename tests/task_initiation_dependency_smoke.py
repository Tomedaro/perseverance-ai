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
from ai_system import task_initiation_codec as codec
from ai_system import task_initiation_contracts as contracts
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

CODEC_COMPAT_ALIASES = {
    "_sha256": "sha256_hex",
    "_canonical_json": "canonical_json",
    "_payload_sha256": "payload_sha256",
    "_strict_json_loads": "strict_json_loads",
}


def _imports_from(path: Path, module: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            imported.update(alias.name for alias in node.names)
    return imported


def _imports_module_as(path: Path, module: str, imported_name: str, alias: str) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == module
        and any(
            item.name == imported_name and item.asname == alias
            for item in node.names
        )
        for node in ast.walk(tree)
    )


def _attribute_names(path: Path, owner: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == owner
    }


print("=== direct private ownership ===")
codec_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_codec.py"
contracts_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_contracts.py"
private_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_private.py"
store_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_store.py"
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

print("=== direct codec ownership ===")
codec_tree = ast.parse(codec_path.read_text(encoding="utf-8"), filename=str(codec_path))
check(
    not any(
        (
            isinstance(node, ast.Import)
            and any(alias.name == "ai_system" or alias.name.startswith("ai_system.") for alias in node.names)
        )
        or (
            isinstance(node, ast.ImportFrom)
            and node.module is not None
            and (node.module == "ai_system" or node.module.startswith("ai_system."))
        )
        for node in ast.walk(codec_tree)
    ),
    "codec has no ai_system dependency",
)

for path in (store_path, kernel_path, cli_path):
    check(
        _imports_module_as(path, "ai_system", "task_initiation_codec", "codec"),
        f"{path.name} imports task_initiation_codec directly",
    )
    check(
        set(CODEC_COMPAT_ALIASES).isdisjoint(_attribute_names(path, "c")),
        f"{path.name} does not reach codec helpers through contracts",
    )

for path in (contracts_path, private_path):
    defined = {
        node.name
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    check(
        set(CODEC_COMPAT_ALIASES).isdisjoint(defined),
        f"{path.name} defines no duplicate codec implementation",
    )

print("=== runtime identity and compatibility aliases ===")
for module, label in ((contracts, "contracts"), (private, "private")):
    for compatibility_name, owner_name in CODEC_COMPAT_ALIASES.items():
        check(
            getattr(module, compatibility_name) is getattr(codec, owner_name),
            f"{label}.{compatibility_name} aliases codec.{owner_name}",
        )
check(store._sha256 is codec.sha256_hex, "store._sha256 remains a codec compatibility alias")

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

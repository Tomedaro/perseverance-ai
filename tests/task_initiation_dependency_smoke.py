"""Dependency-boundary checks for task-initiation implementation modules.

This test protects ownership boundaries introduced by the maintainability
refactor: codec functions, reducer transitions, error classes, and shared
private types must be imported from their actual owners rather than indirectly
through contracts or the SQLite store. Reducer operations must not be re-exported through the contracts module.
"""

from __future__ import annotations

import ast
from pathlib import Path

from ai_system import task_initiation_cli as cli
from ai_system import task_initiation_codec as codec
from ai_system import task_initiation_contracts as contracts
from ai_system import task_initiation_kernel as kernel
from ai_system import task_initiation_errors as errors
from ai_system import task_initiation_private as private
from ai_system import task_initiation_reducer as reducer
from ai_system import task_initiation_schema as schema
from ai_system import task_initiation_store as store

import task_initiation_test_support as support


def verify(condition: bool, description: str) -> None:
    support.check(description, condition)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PRIVATE_OWNED_NAMES = frozenset({
    "InteractionPolicy",
    "ValidatedBundle",
    "_interaction_policy_from_json",
    "_interaction_policy_to_json",
})

ERROR_OWNED_NAMES = frozenset({
    "KernelBusyError",
    "KernelCorruptionError",
    "KernelNotFoundError",
    "KernelRefusalError",
    "KernelStorageError",
})


REDUCER_OWNED_NAMES = frozenset({
    "resolve_task",
    "task_fingerprint",
    "_reservation_key",
    "_reserve_message",
    "_require_phase",
    "_require_pre_card_deadline",
    "_resolved_task_label",
    "_earliest_epoch",
    "_ingest_stuck",
    "_new_interaction",
    "_attach_resolved_task",
    "_supersede_task_changed",
    "_verify_task_at_gate",
    "_record_context_prepared",
    "_record_proposal_validated",
    "_find_revision",
    "_current_revision",
    "_record_card_published",
    "_record_card_receipt",
    "_record_delivery_result",
    "_apply_response",
    "_advance_time",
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


codec_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_codec.py"
errors_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_errors.py"
contracts_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_contracts.py"
private_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_private.py"
reducer_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_reducer.py"
schema_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_schema.py"
store_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_store.py"
kernel_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_kernel.py"
cli_path = PROJECT_ROOT / "python" / "ai_system" / "task_initiation_cli.py"


print("=== direct error ownership ===")
errors_tree = ast.parse(errors_path.read_text(encoding="utf-8"), filename=str(errors_path))
verify(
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
        for node in ast.walk(errors_tree)
    ),
    "errors module has no ai_system dependency",
)
for path in (private_path, store_path, kernel_path, cli_path):
    if path == private_path:
        verify(
            _imports_module_as(path, "ai_system", "task_initiation_errors", "error_types"),
            "private imports the error module directly as error_types",
        )
    else:
        imported = _imports_from(path, "ai_system.task_initiation_errors")
        verify(ERROR_OWNED_NAMES <= imported, f"{path.name} imports required errors directly")
    verify(ERROR_OWNED_NAMES.isdisjoint(_imports_from(path, "ai_system.task_initiation_private")),
           f"{path.name} does not reach errors through private")
    verify(ERROR_OWNED_NAMES.isdisjoint(_imports_from(path, "ai_system.task_initiation_store")),
           f"{path.name} does not reach errors through store")

print("=== test error imports target the owner ===")
for path in (
    PROJECT_ROOT / "tests" / "m2_support.py",
    PROJECT_ROOT / "tests" / "task_initiation_acceptance_smoke.py",
    PROJECT_ROOT / "tests" / "task_initiation_integrity_smoke.py",
    PROJECT_ROOT / "tests" / "task_initiation_kernel_smoke.py",
    PROJECT_ROOT / "tests" / "task_initiation_schema_signature_smoke.py",
    PROJECT_ROOT / "tests" / "task_initiation_state_machine_structure_smoke.py",
):
    source = path.read_text(encoding="utf-8")
    verify(
        "task_initiation_private import Kernel" not in source
        and "task_initiation_store import Kernel" not in source,
        f"{path.name} does not import errors through private/store",
    )

print("=== direct private ownership ===")
kernel_private = _imports_from(kernel_path, "ai_system.task_initiation_private")
kernel_store = _imports_from(kernel_path, "ai_system.task_initiation_store")
cli_store = _imports_from(cli_path, "ai_system.task_initiation_store")
verify(PRIVATE_OWNED_NAMES <= kernel_private,
      "kernel imports all shared private-owned names from task_initiation_private")
verify(PRIVATE_OWNED_NAMES.isdisjoint(kernel_store),
      "kernel does not import private-owned names through task_initiation_store")
verify(PRIVATE_OWNED_NAMES.isdisjoint(cli_store),
      "CLI does not import private-owned names through task_initiation_store")
verify(cli_store == {"default_state_dir"},
      "CLI imports only the store-owned default_state_dir from task_initiation_store")

print("=== direct codec ownership ===")
codec_tree = ast.parse(codec_path.read_text(encoding="utf-8"), filename=str(codec_path))
verify(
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
    verify(
        _imports_module_as(path, "ai_system", "task_initiation_codec", "codec"),
        f"{path.name} imports task_initiation_codec directly",
    )
    verify(
        set(CODEC_COMPAT_ALIASES).isdisjoint(_attribute_names(path, "c")),
        f"{path.name} does not reach codec helpers through contracts",
    )

for path in (contracts_path, private_path):
    defined = {
        node.name
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    verify(
        set(CODEC_COMPAT_ALIASES).isdisjoint(defined),
        f"{path.name} defines no duplicate codec implementation",
    )


print("=== direct schema ownership ===")
schema_tree = ast.parse(schema_path.read_text(encoding="utf-8"), filename=str(schema_path))
schema_import_modules = {
    node.module
    for node in ast.walk(schema_tree)
    if isinstance(node, ast.ImportFrom) and node.module is not None
}
verify(
    schema_import_modules <= {
        "__future__",
        "typing",
        "ai_system.task_initiation_errors",
    },
    "schema depends only on stdlib and the dependency-free error taxonomy",
)
verify(
    _imports_module_as(store_path, "ai_system", "task_initiation_schema", "schema"),
    "store imports task_initiation_schema directly",
)
store_defined = {
    node.name
    for node in ast.walk(ast.parse(store_path.read_text(encoding="utf-8"), filename=str(store_path)))
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
}
for obsolete_name in (
    "SchemaSignature",
    "TableSignature",
    "NamedIndexSignature",
    "AutoIndexSignature",
    "IndexColumnSignature",
    "ForeignKeySignature",
    "TableOptionsSignature",
    "_schema_signature",
    "_expected_schema_signature",
    "_build_expected_schema_signature",
    "_normalize_schema_sql",
    "_sql_string_literal",
    "_validate_schema_structure",
):
    verify(
        obsolete_name not in store_defined,
        f"store no longer owns schema implementation {obsolete_name}",
    )
for owned_name in (
    "SCHEMA_VERSION",
    "SCHEMA_DDL_STATEMENTS",
    "SchemaSignature",
    "schema_signature",
    "expected_schema_signature",
    "validate_schema_structure",
):
    verify(hasattr(schema, owned_name), f"schema module owns {owned_name}")

print("=== direct reducer ownership ===")
reducer_tree = ast.parse(reducer_path.read_text(encoding="utf-8"), filename=str(reducer_path))
reducer_import_modules = {
    node.module
    for node in ast.walk(reducer_tree)
    if isinstance(node, ast.ImportFrom) and node.module is not None
}
verify(
    not any(
        module in {
            "ai_system.task_initiation_private",
            "ai_system.task_initiation_store",
            "ai_system.task_initiation_kernel",
            "ai_system.task_initiation_cli",
        }
        for module in reducer_import_modules
    ),
    "reducer does not depend on private, store, kernel, or CLI layers",
)

for path in (private_path, store_path, kernel_path):
    verify(
        _imports_module_as(path, "ai_system", "task_initiation_reducer", "r"),
        f"{path.name} imports task_initiation_reducer directly",
    )
    verify(
        REDUCER_OWNED_NAMES.isdisjoint(_attribute_names(path, "c")),
        f"{path.name} does not reach reducer operations through contracts",
    )

for path, alias in (
    (PROJECT_ROOT / "tests" / "task_initiation_domain_smoke.py", "r"),
    (PROJECT_ROOT / "tests" / "task_initiation_integrity_smoke.py", "r"),
    (PROJECT_ROOT / "tests" / "task_initiation_kernel_smoke.py", "reducer"),
):
    verify(
        REDUCER_OWNED_NAMES.isdisjoint(_attribute_names(path, "c")),
        f"{path.name} does not exercise reducer operations through contracts",
    )
    verify(
        _imports_module_as(path, "ai_system", "task_initiation_reducer", alias),
        f"{path.name} imports task_initiation_reducer as {alias}",
    )

contract_defined_functions = {
    node.name
    for node in ast.walk(ast.parse(contracts_path.read_text(encoding="utf-8"), filename=str(contracts_path)))
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
}
verify(
    REDUCER_OWNED_NAMES.isdisjoint(contract_defined_functions),
    "contracts defines no duplicate reducer implementation",
)
verify(
    REDUCER_OWNED_NAMES <= set(reducer.__dict__),
    "reducer module owns the complete transition surface",
)
verify(
    "__getattr__" not in contract_defined_functions,
    "contracts has no dynamic reducer compatibility export hook",
)

print("=== runtime identity and compatibility aliases ===")
for module, label in ((contracts, "contracts"), (private, "private")):
    for compatibility_name, owner_name in CODEC_COMPAT_ALIASES.items():
        verify(
            getattr(module, compatibility_name) is getattr(codec, owner_name),
            f"{label}.{compatibility_name} aliases codec.{owner_name}",
        )
verify(store._sha256 is codec.sha256_hex, "store._sha256 remains a codec compatibility alias")

for name in sorted(REDUCER_OWNED_NAMES):
    verify(
        not hasattr(contracts, name),
        f"contracts does not expose reducer-owned {name}",
    )

for name in sorted(PRIVATE_OWNED_NAMES):
    verify(
        getattr(kernel, name) is getattr(private, name),
        f"kernel.{name} preserves identity with private owner",
    )

for name in sorted(ERROR_OWNED_NAMES):
    verify(not hasattr(private, name), f"private does not re-export error-owned {name}")
    for module, label in ((kernel, "kernel"), (store, "store"), (cli, "cli")):
        verify(
            getattr(module, name) is getattr(errors, name),
            f"{label}.{name} preserves identity with errors owner",
        )

support.finish("dependency_smoke")

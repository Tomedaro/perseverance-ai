"""Authoritative SQLite schema for the task-initiation kernel.

This module owns the version-1 DDL, canonical structural signatures, and the
single production validation path.  It does not own filesystem security,
connections, transactions, row validation, or lifecycle semantics.
"""

from __future__ import annotations

import functools
import sqlite3
from typing import NamedTuple

from ai_system.task_initiation_errors import KernelCorruptionError

SCHEMA_VERSION = 1

SCHEMA_DDL_STATEMENTS = (
    """CREATE TABLE interactions (
    event_id TEXT PRIMARY KEY,
    interaction_id TEXT NOT NULL UNIQUE,
    aggregate_json TEXT NOT NULL,
    state_version INTEGER NOT NULL CHECK (state_version > 0),
    phase TEXT NOT NULL CHECK (phase IN ('awaiting_response','observing')),
    terminal_status TEXT CHECK (
        terminal_status IS NULL OR
        terminal_status IN ('completed','expired','superseded','refused','failed')
    ),
    next_deadline_epoch INTEGER CHECK (
        next_deadline_epoch IS NULL OR next_deadline_epoch > 0
    ),
    last_observed_at_epoch INTEGER NOT NULL CHECK (last_observed_at_epoch > 0),
    created_at_epoch INTEGER NOT NULL CHECK (created_at_epoch > 0),
    updated_at_epoch INTEGER NOT NULL CHECK (
        updated_at_epoch > 0 AND updated_at_epoch >= created_at_epoch
    ),
    interaction_policy_json TEXT NOT NULL
)""",
    """CREATE TABLE messages (
    kind TEXT NOT NULL CHECK (kind IN ('stuck','response')),
    message_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL CHECK (length(payload_sha256) = 64),
    payload_json TEXT NOT NULL,
    event_id TEXT NOT NULL
        REFERENCES interactions(event_id) ON DELETE CASCADE,
    result_json TEXT NOT NULL,
    recorded_at_epoch INTEGER NOT NULL CHECK (recorded_at_epoch > 0),
    PRIMARY KEY (kind, message_id)
)""",
    """CREATE TABLE card_index (
    card_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL
        REFERENCES interactions(event_id) ON DELETE CASCADE,
    revision INTEGER NOT NULL CHECK (revision > 0),
    UNIQUE (event_id, revision)
)""",
    """CREATE INDEX interactions_active_deadline_idx
    ON interactions(terminal_status, next_deadline_epoch, event_id)""",
)


class IndexColumnSignature(NamedTuple):
    seqno: int
    cid: int
    name: str | None
    desc: bool
    coll: str
    key: bool


class NamedIndexSignature(NamedTuple):
    table_name: str
    index_name: str
    sql_normalized: str | None
    unique: bool
    origin: str
    partial: bool
    columns: tuple[IndexColumnSignature, ...]


class AutoIndexSignature(NamedTuple):
    table_name: str
    unique: bool
    origin: str
    partial: bool
    columns: tuple[IndexColumnSignature, ...]


class ForeignKeySignature(NamedTuple):
    id: int
    seq: int
    table: str
    from_: str
    to: str
    on_update: str
    on_delete: str
    match: str


class TableSignature(NamedTuple):
    table_name: str
    sql_normalized: str | None
    columns: tuple[tuple, ...]
    foreign_keys: tuple[ForeignKeySignature, ...]
    named_indexes: tuple[NamedIndexSignature, ...]
    auto_indexes: tuple[AutoIndexSignature, ...]


class TableOptionsSignature(NamedTuple):
    table_list_supported: bool
    entries: tuple[tuple, ...]


class SchemaSignature(NamedTuple):
    user_version: int
    user_objects: tuple[tuple[str, str, str, str | None], ...]
    tables: tuple[TableSignature, ...]
    table_options: TableOptionsSignature


def sql_string_literal(value: str) -> str:
    """Return *value* as a safe single-quoted SQL string literal."""
    if not isinstance(value, str):
        raise KernelCorruptionError(
            f"sql_string_literal: expected string, got {type(value).__name__}"
        )
    if "\x00" in value:
        raise KernelCorruptionError("sql_string_literal: contains NUL")
    return "'" + value.replace("'", "''") + "'"


def normalize_schema_sql(sql: str | None) -> str | None:
    """Normalize whitespace outside SQL literals, identifiers, and comments."""
    if sql is None:
        return None
    if not isinstance(sql, str):
        raise KernelCorruptionError(
            "normalize_schema_sql: expected string or None, "
            f"got {type(sql).__name__}"
        )
    result: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            result.append("--")
            i += 2
            while i < n and sql[i] != "\n":
                result.append(sql[i])
                i += 1
            if i < n:
                result.append("\n")
                i += 1
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            j = sql.find("*/", i + 2)
            if j == -1:
                raise KernelCorruptionError(
                    "normalize_schema_sql: unterminated block comment"
                )
            result.append(sql[i : j + 2])
            i = j + 2
            continue
        if ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            else:
                raise KernelCorruptionError(
                    "normalize_schema_sql: unterminated single-quoted literal"
                )
            result.append(sql[start:i])
            continue
        if ch == '"':
            start = i
            i += 1
            while i < n:
                if sql[i] == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            else:
                raise KernelCorruptionError(
                    "normalize_schema_sql: unterminated double-quoted identifier"
                )
            result.append(sql[start:i])
            continue
        if ch == "`":
            start = i
            i += 1
            while i < n:
                if sql[i] == "`":
                    if i + 1 < n and sql[i + 1] == "`":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            else:
                raise KernelCorruptionError(
                    "normalize_schema_sql: unterminated backtick identifier"
                )
            result.append(sql[start:i])
            continue
        if ch == "[":
            j = sql.find("]", i + 1)
            if j == -1:
                raise KernelCorruptionError(
                    "normalize_schema_sql: unterminated bracket identifier"
                )
            result.append(sql[i : j + 1])
            i = j + 1
            continue
        if ch.isspace():
            if result and result[-1] != " ":
                result.append(" ")
            i += 1
            continue
        result.append(ch)
        i += 1
    normalized = "".join(result).strip()
    return normalized if normalized else None


def _auto_index_sort_key(index: AutoIndexSignature) -> tuple:
    def safe(value):
        if value is None:
            return (0, "")
        if isinstance(value, bool):
            return (1, int(value))
        if isinstance(value, int):
            return (2, value)
        return (3, str(value))

    return (
        safe(index.table_name),
        safe(index.unique),
        safe(index.origin),
        safe(index.partial),
        tuple(
            (
                safe(column.seqno),
                safe(column.cid),
                safe(column.name),
                safe(column.desc),
                safe(column.coll),
                safe(column.key),
            )
            for column in index.columns
        ),
    )


def schema_signature(conn: sqlite3.Connection) -> SchemaSignature:
    """Extract the canonical main-schema signature from *conn*.

    The connection must use ``sqlite3.Row`` as its row factory.
    """
    uv_row = conn.execute("PRAGMA main.user_version").fetchone()
    user_version = uv_row[0] if uv_row else 0

    object_rows = conn.execute(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema "
        "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ).fetchall()
    user_objects = tuple(
        (
            row["type"],
            row["name"],
            row["tbl_name"],
            normalize_schema_sql(row["sql"]),
        )
        for row in object_rows
    )
    object_sql = {(kind, name): sql for kind, name, _owner, sql in user_objects}

    tables: list[TableSignature] = []
    for row in object_rows:
        if row["type"] != "table":
            continue
        table_name = row["name"]
        columns = conn.execute(
            f"PRAGMA main.table_xinfo({sql_string_literal(table_name)})"
        ).fetchall()
        column_signature = tuple(
            (
                column["cid"],
                column["name"],
                column["type"],
                column["notnull"],
                column["dflt_value"],
                column["pk"],
                column["hidden"],
            )
            for column in columns
        )

        foreign_keys = conn.execute(
            f"PRAGMA main.foreign_key_list({sql_string_literal(table_name)})"
        ).fetchall()
        foreign_key_signature = tuple(
            ForeignKeySignature(
                foreign_key["id"],
                foreign_key["seq"],
                foreign_key["table"],
                foreign_key["from"],
                foreign_key["to"],
                foreign_key["on_update"],
                foreign_key["on_delete"],
                foreign_key["match"],
            )
            for foreign_key in foreign_keys
        )

        indexes = conn.execute(
            f"PRAGMA main.index_list({sql_string_literal(table_name)})"
        ).fetchall()
        named_indexes: list[NamedIndexSignature] = []
        automatic_indexes: list[AutoIndexSignature] = []
        for index in indexes:
            index_name = index["name"]
            index_columns = conn.execute(
                f"PRAGMA main.index_xinfo({sql_string_literal(index_name)})"
            ).fetchall()
            columns_signature = tuple(
                IndexColumnSignature(
                    column["seqno"],
                    column["cid"],
                    column["name"],
                    bool(column["desc"]),
                    column["coll"],
                    bool(column["key"]),
                )
                for column in index_columns
            )
            if index_name.startswith("sqlite_autoindex_") or index["origin"] in (
                "pk",
                "u",
            ):
                automatic_indexes.append(
                    AutoIndexSignature(
                        table_name,
                        bool(index["unique"]),
                        index["origin"],
                        bool(index["partial"]),
                        columns_signature,
                    )
                )
            else:
                named_indexes.append(
                    NamedIndexSignature(
                        table_name,
                        index_name,
                        object_sql.get(("index", index_name)),
                        bool(index["unique"]),
                        index["origin"],
                        bool(index["partial"]),
                        columns_signature,
                    )
                )
        named_indexes.sort(key=lambda index: index.index_name)
        automatic_indexes.sort(key=_auto_index_sort_key)
        tables.append(
            TableSignature(
                table_name,
                normalize_schema_sql(row["sql"]),
                column_signature,
                foreign_key_signature,
                tuple(named_indexes),
                tuple(automatic_indexes),
            )
        )
    tables.sort(key=lambda table: table.table_name)

    table_list_supported = False
    table_list_entries: list[tuple] = []
    cursor = conn.execute("PRAGMA main.table_list")
    if cursor.description is not None:
        column_names = [description[0] for description in cursor.description]
        required = {"name", "type", "ncol", "wr", "strict"}
        missing = required - set(column_names)
        if missing:
            raise KernelCorruptionError(
                f"table_list: missing required fields: {sorted(missing)}"
            )
        table_list_supported = True
        private_names = {table.table_name for table in tables}
        for entry in cursor.fetchall():
            if entry["name"] in private_names:
                table_list_entries.append(
                    (
                        entry["name"],
                        entry["type"],
                        entry["ncol"],
                        entry["wr"],
                        entry["strict"],
                    )
                )
        found_names = {entry[0] for entry in table_list_entries}
        if found_names != private_names:
            raise KernelCorruptionError(
                "table_list: private table rows mismatch: "
                f"expected {sorted(private_names)}, got {sorted(found_names)}"
            )

    return SchemaSignature(
        user_version,
        user_objects,
        tuple(tables),
        TableOptionsSignature(
            table_list_supported,
            tuple(sorted(table_list_entries)),
        ),
    )


def build_expected_schema_signature() -> SchemaSignature:
    """Build the version-1 schema in memory and inspect it with production code."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        for statement in SCHEMA_DDL_STATEMENTS:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        return schema_signature(connection)
    finally:
        connection.close()


@functools.lru_cache(maxsize=1)
def expected_schema_signature() -> SchemaSignature:
    """Return the immutable canonical version-1 schema signature."""
    return build_expected_schema_signature()


def _format_object_key(key: tuple[str, str, str]) -> str:
    kind, name, owner = key
    if kind == "index":
        return f"index {name} on {owner}"
    return f"{kind} {name}"


def _first_column_difference(
    table_name: str,
    position: int,
    expected_column: tuple,
    actual_column: tuple,
) -> str:
    fields = ("cid", "name", "type", "notnull", "default", "pk", "hidden")
    for field, expected_value, actual_value in zip(
        fields, expected_column, actual_column
    ):
        if actual_value != expected_value:
            return (
                f"{table_name}: column {position} {field} "
                f"{actual_value!r} != expected {expected_value!r}"
            )
    return f"{table_name}: column {position} mismatch"


def _first_schema_difference(
    expected: SchemaSignature,
    actual: SchemaSignature,
) -> str:
    if actual.user_version != expected.user_version:
        return (
            f"user_version {actual.user_version} != expected {expected.user_version}"
        )

    expected_objects = {
        (kind, name, owner): sql
        for kind, name, owner, sql in expected.user_objects
    }
    actual_objects = {
        (kind, name, owner): sql
        for kind, name, owner, sql in actual.user_objects
    }
    missing_objects = sorted(expected_objects.keys() - actual_objects.keys())
    unexpected_objects = sorted(actual_objects.keys() - expected_objects.keys())
    if missing_objects:
        return "missing " + _format_object_key(missing_objects[0])
    if unexpected_objects:
        return "unexpected " + _format_object_key(unexpected_objects[0])

    expected_tables = {table.table_name: table for table in expected.tables}
    actual_tables = {table.table_name: table for table in actual.tables}
    missing_tables = sorted(expected_tables.keys() - actual_tables.keys())
    unexpected_tables = sorted(actual_tables.keys() - expected_tables.keys())
    if missing_tables:
        return f"missing table {missing_tables[0]}"
    if unexpected_tables:
        return f"unexpected table {unexpected_tables[0]}"

    for table_name in sorted(expected_tables):
        wanted = expected_tables[table_name]
        found = actual_tables[table_name]
        if len(found.columns) != len(wanted.columns):
            return (
                f"{table_name}: expected {len(wanted.columns)} columns, "
                f"got {len(found.columns)}"
            )
        for position, (expected_column, actual_column) in enumerate(
            zip(wanted.columns, found.columns)
        ):
            if actual_column != expected_column:
                return _first_column_difference(
                    table_name, position, expected_column, actual_column
                )
        if found.foreign_keys != wanted.foreign_keys:
            missing_foreign_keys = sorted(
                set(wanted.foreign_keys) - set(found.foreign_keys)
            )
            unexpected_foreign_keys = sorted(
                set(found.foreign_keys) - set(wanted.foreign_keys)
            )
            if missing_foreign_keys:
                return (
                    f"{table_name}: missing foreign key "
                    f"{missing_foreign_keys[0]!r}"
                )
            if unexpected_foreign_keys:
                return (
                    f"{table_name}: unexpected foreign key "
                    f"{unexpected_foreign_keys[0]!r}"
                )
            return f"{table_name}: foreign-key mismatch"
        if found.named_indexes != wanted.named_indexes:
            missing_named = sorted(
                set(wanted.named_indexes) - set(found.named_indexes),
                key=lambda index: index.index_name,
            )
            unexpected_named = sorted(
                set(found.named_indexes) - set(wanted.named_indexes),
                key=lambda index: index.index_name,
            )
            if missing_named:
                return f"{table_name}: missing named index {missing_named[0].index_name}"
            if unexpected_named:
                return (
                    f"{table_name}: unexpected named index "
                    f"{unexpected_named[0].index_name}"
                )
            return f"{table_name}: named-index mismatch"
        if found.auto_indexes != wanted.auto_indexes:
            missing_automatic = sorted(
                set(wanted.auto_indexes) - set(found.auto_indexes),
                key=_auto_index_sort_key,
            )
            unexpected_automatic = sorted(
                set(found.auto_indexes) - set(wanted.auto_indexes),
                key=_auto_index_sort_key,
            )
            if missing_automatic:
                return (
                    f"{table_name}: missing automatic index/constraint "
                    f"{missing_automatic[0]!r}"
                )
            if unexpected_automatic:
                return (
                    f"{table_name}: unexpected automatic index/constraint "
                    f"{unexpected_automatic[0]!r}"
                )
            return f"{table_name}: automatic-index/constraint mismatch"
        if found.sql_normalized != wanted.sql_normalized:
            return f"{table_name}: normalized table SQL mismatch"

    for key in sorted(expected_objects):
        if actual_objects[key] != expected_objects[key]:
            return f"schema SQL mismatch for {_format_object_key(key)}"

    if actual.table_options != expected.table_options:
        return (
            "table options mismatch: "
            f"got {actual.table_options!r}, expected {expected.table_options!r}"
        )
    return "schema signatures differ"


def validate_schema_structure(conn: sqlite3.Connection) -> None:
    """Validate *conn* against the sole authoritative version-1 signature."""
    actual = schema_signature(conn)
    expected = expected_schema_signature()
    if actual != expected:
        raise KernelCorruptionError(
            "schema mismatch: " + _first_schema_difference(expected, actual)
        )

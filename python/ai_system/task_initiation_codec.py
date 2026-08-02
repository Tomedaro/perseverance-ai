"""Internal JSON and hashing primitives for task initiation.

This module is deliberately dependency-free within ``ai_system``.

It owns:
- strict JSON decoding shared by ingress and persistence boundaries;
- the project-specific canonical JSON bytes used after validation for hashing,
  idempotency, persistence, replay, and integrity checks;
- SHA-256 helpers over bytes and canonical payloads.

The canonical form is an internal representation, not a public wire-format
requirement and not an implementation of RFC 8785/JCS. Transports may submit
semantically equivalent JSON with different whitespace or key order. Once
real persisted data exists, changing these bytes requires an explicit storage
migration or version change.

Callers remain responsible for mapping ``ValueError`` (including
``json.JSONDecodeError`` and ``UnicodeDecodeError``) into their own contract,
refusal, CLI, or corruption errors.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping


def sha256_hex(data: bytes) -> str:
    """Return the lowercase hexadecimal SHA-256 digest of *data*."""
    return hashlib.sha256(data).hexdigest()


def canonical_json(data: Mapping[str, Any]) -> bytes:
    """Encode a mapping using the task-initiation internal canonical form."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def strict_json_loads(raw: str | bytes) -> Any:
    """Decode JSON while rejecting duplicate keys and non-finite numbers."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")

    def object_pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: set[str] = set()
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in seen:
                raise ValueError(f"duplicate object key: {key!r}")
            seen.add(key)
            result[key] = value
        return result

    def parse_constant(constant: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {constant}")

    def parse_float(raw_float: str) -> float:
        value = float(raw_float)
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError(f"non-finite float rejected: {raw_float}")
        return value

    return json.loads(
        raw,
        object_pairs_hook=object_pairs_hook,
        parse_constant=parse_constant,
        parse_float=parse_float,
    )


def payload_sha256(data: Mapping[str, Any]) -> str:
    """Hash the internal canonical JSON representation of *data*."""
    return sha256_hex(canonical_json(data))

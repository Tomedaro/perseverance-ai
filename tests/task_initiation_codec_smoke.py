"""Characterization checks for task-initiation JSON and hashing semantics."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Callable

from ai_system import task_initiation_codec as codec
from ai_system import task_initiation_private as private

import task_initiation_test_support as support

check = support.check


def verify(condition: bool, description: str) -> None:
    support.check(description, condition)


def _raises(
    exc_type: type[BaseException],
    fn: Callable[..., Any],
    *args: Any,
) -> BaseException | None:
    try:
        fn(*args)
    except exc_type as exc:
        check(f"{fn.__name__} raises {exc_type.__name__}", True)
        return exc
    except BaseException as exc:
        check(
            f"{fn.__name__} raises {exc_type.__name__} "
            f"(got {type(exc).__name__})",
            False,
        )
        return exc
    check(f"{fn.__name__} raises {exc_type.__name__}", False)
    return None


print("=== canonical byte representation ===")
simple = {"b": 2, "a": 1}
simple_bytes = b'{"a":1,"b":2}'
verify(codec.canonical_json(simple) == simple_bytes, "sorts keys and removes whitespace")
verify(
    codec.canonical_json({"a": 1, "b": 2}) == codec.canonical_json(simple),
    "mapping insertion order does not affect bytes",
)
verify(
    codec.payload_sha256(simple)
    == "43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777",
    "payload hash is stable for canonical fixture",
)
verify(
    codec.sha256_hex(simple_bytes) == hashlib.sha256(simple_bytes).hexdigest(),
    "sha256_hex matches hashlib",
)

unicode_fixture = {"é": "雪", "a": [True, None, 1.5]}
unicode_bytes = b'{"a":[true,null,1.5],"\\u00e9":"\\u96ea"}'
verify(
    codec.canonical_json(unicode_fixture) == unicode_bytes,
    "preserves the existing ASCII-escaped Unicode representation",
)
verify(
    codec.payload_sha256(unicode_fixture)
    == "913ba8dca096baa062b0413c5e1f21920c08c3d6fdfcf218139e271ff5feb38e",
    "Unicode fixture hash is stable",
)

for nonfinite in (float("nan"), float("inf"), float("-inf")):
    _raises(ValueError, codec.canonical_json, {"value": nonfinite})


print("=== strict decoding ===")
verify(codec.strict_json_loads(simple_bytes) == simple, "decodes canonical bytes")
verify(codec.strict_json_loads('{"a":1}') == {"a": 1}, "decodes text input")
verify(
    codec.strict_json_loads('{"outer":{"a":1},"items":[1,2]}')
    == {"outer": {"a": 1}, "items": [1, 2]},
    "decodes nested structures",
)

duplicate = _raises(ValueError, codec.strict_json_loads, '{"a":1,"a":2}')
verify(
    duplicate is not None and "duplicate object key" in str(duplicate),
    "duplicate-key error remains descriptive",
)
nested_duplicate = _raises(
    ValueError,
    codec.strict_json_loads,
    '{"outer":{"a":1,"a":2}}',
)
verify(
    nested_duplicate is not None and "duplicate object key" in str(nested_duplicate),
    "nested duplicate keys are rejected",
)
for constant in ("NaN", "Infinity", "-Infinity"):
    exc = _raises(ValueError, codec.strict_json_loads, f'{{"value":{constant}}}')
    verify(
        exc is not None and "non-finite JSON constant rejected" in str(exc),
        f"{constant} rejection remains classified",
    )
overflow = _raises(ValueError, codec.strict_json_loads, '{"value":1e400}')
verify(
    overflow is not None and "non-finite float rejected" in str(overflow),
    "overflowing finite syntax is rejected after float conversion",
)
_raises(json.JSONDecodeError, codec.strict_json_loads, '{"a":')
_raises(UnicodeDecodeError, codec.strict_json_loads, b'{"a":"\xff"}')


print("=== persisted policy representation ===")
policy = private.InteractionPolicy()
expected_policy = (
    '{"card_ttl_seconds":900,"context_ttl_seconds":300,'
    '"max_card_revisions":3,"max_future_skew_seconds":300,'
    '"observation_seconds":600,'
    '"policy_version":"task_initiation_interaction_policy.v1",'
    '"start_countdown_seconds_cap":600,"stuck_ttl_seconds":7200,'
    '"tiny_start_minutes_cap":10}'
)
verify(policy.to_canonical_json() == expected_policy, "default policy bytes remain stable")
verify(
    private._interaction_policy_from_json(expected_policy).to_canonical_json()
    == expected_policy,
    "policy decode/re-encode remains byte-stable",
)
custom_policy = private.InteractionPolicy(
    stuck_ttl_seconds=61,
    max_future_skew_seconds=0,
    max_card_revisions=1,
    tiny_start_minutes_cap=2,
    start_countdown_seconds_cap=15,
    observation_seconds=45,
    context_ttl_seconds=30,
    card_ttl_seconds=90,
)
custom_json = custom_policy.to_canonical_json()
verify(
    custom_json == codec.canonical_json(json.loads(custom_json)).decode("utf-8"),
    "custom policy uses the shared canonical representation",
)

support.finish("codec_smoke")

"""Pure contract candidates for the task-initiation first loop.

This module defines exactly five stable boundary validators and one provisional
Receipt validator (absent from the frozen set). The private pure aggregate
reducer lives in ``task_initiation_reducer``. No I/O, service, database,
transport, or kernel runtime lives here.

The public validators enforce wire/model structure. Trial limits such as clock
skew, countdown duration, proposal duration, context collection bounds, request
TTL, and revision ceilings are enforced by private policy gates/reducer helpers
and remain overrideable runtime policy rather than schema identity.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Mapping

from ai_system.task_initiation_codec import (
    canonical_json as _canonical_json,
    payload_sha256 as _payload_sha256,
    sha256_hex as _sha256,
    strict_json_loads as _strict_json_loads,
)

from ai_system.obsidian_contracts import (
    DIRECT_EXECUTION_FIELDS,
    contains_direct_execution,
)

# ---------------------------------------------------------------------------
# Private trial-policy defaults (not schema identity)
# ---------------------------------------------------------------------------

_STUCK_TTL_SECONDS = 7200
_MAX_FUTURE_CLOCK_SKEW_SECONDS = 300
_MAX_CARD_REVISIONS = 3
_START_COUNTDOWN_SECONDS_CAP = 600
_TINY_START_MINUTES_CAP = 10
_OBSERVATION_SECONDS = 600

_DEFAULT_CONTEXT_POLICY: dict[str, int] = {
    "max_recent_interactions": 8,
    "max_helper_material": 8,
    "max_provenance": 16,
    "max_omissions": 16,
    "max_helper_excerpt_chars": 1000,
}

# ---------------------------------------------------------------------------
# Enums / constant sets (public)
# ---------------------------------------------------------------------------

TASK_REF_SOURCES: frozenset[str] = frozenset({"tasknotes"})

RESPONSE_ACTIONS: frozenset[str] = frozenset(
    {"start", "shrink", "blocked", "defer", "dismiss"}
)

BLOCKER_CATEGORIES: frozenset[str] = frozenset({
    "too_big",
    "unclear_next_step",
    "waiting_for",
    "low_energy",
    "distracted",
    "perfectionism",
    "other",
})

TINY_START_KINDS: frozenset[str] = frozenset({"physical", "digital"})

CARD_BUTTONS: tuple[dict[str, str], ...] = (
    {"id": "start", "label": "Start"},
    {"id": "shrink", "label": "Shrink"},
    {"id": "blocked", "label": "Blocked"},
    {"id": "defer", "label": "Defer"},
)

CONTEXT_POLICY_VERSION = "task_initiation_context_allowlist.v1"

PROVENANCE_CATEGORIES: frozenset[str] = frozenset({
    "task",
    "interaction_feedback",
    "linked_project",
    "session_capsule",
    "recent_interaction",
    "helper_accessible",
})

OMISSION_CODES: frozenset[str] = frozenset({
    "stale",
    "privacy",
    "unavailable",
    "empty",
    "oversized",
    "unsafe",
    "excluded_by_policy",
})

TERMINAL_STATUSES: frozenset[str] = frozenset(
    {"completed", "expired", "superseded", "refused", "failed"}
)

# ---------------------------------------------------------------------------
# Schema version identifiers (public)
# ---------------------------------------------------------------------------

SCHEMA_STUCK = "task_initiation_stuck.v1"
SCHEMA_CARD = "task_initiation_card.v1"
SCHEMA_RESPONSE = "task_initiation_response.v1"
SCHEMA_CONTEXT = "task_initiation_context.v1"
SCHEMA_PROPOSAL = "task_initiation_proposal.v1"

_SCHEMA_CARD_RECEIPT = "task_initiation_card_receipt.v1"

ALL_SCHEMA_VERSIONS: frozenset[str] = frozenset({
    SCHEMA_STUCK,
    SCHEMA_CARD,
    SCHEMA_RESPONSE,
    SCHEMA_CONTEXT,
    SCHEMA_PROPOSAL,
})

_TASK_INITIATION_EXTRA_FORBIDDEN: frozenset[str] = frozenset({
    "action",
    "raw_action",
    "action_file",
    "path",
})
_TI_FORBIDDEN_FIELDS: set[str] = set(
    DIRECT_EXECUTION_FIELDS | _TASK_INITIATION_EXTRA_FORBIDDEN
)


class TaskInitiationContractError(ValueError):
    """Validation or policy error with machine-readable code and field."""

    def __init__(self, code: str, field: str) -> None:
        super().__init__(f"{code}: {field}")
        self.code = code
        self.field = field


_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TASK_REF_RE = re.compile(r"^Tasks(/[\w ._@+%!-]+)+\.md$")
# Detect rooted local locations without maintaining an incomplete list of Unix
# roots.  The negative look-behind avoids matching the path portion of an
# ordinary URL (``https://``) while rejecting even single-component rooted
# paths such as ``/secret`` as well as ``/nix/store/...`` and Windows paths.
# Detect rooted local locations without maintaining an incomplete list of Unix
# roots.  The negative look-behind avoids matching the path portion of an
# ordinary URL (``https://``) while rejecting even single-component rooted
# paths such as ``/secret`` as well as ``/nix/store/...`` and Windows paths.
# Also catches UNC paths (``\\server\share\file``), Windows drive paths using
# either ``\`` or ``/``, tilde-prefixed paths, and rooted ``file:`` URIs
# (``file:///path`` and ``file://host/path``).
_ABSOLUTE_PATH_RE = re.compile(
    r"(?<![:/\w])/(?:[^\s,;)\]\"']+)"
    r"|(?<![\w])[A-Za-z]:(?:\\|/)(?:[^\s,;)\]\"']+)"
    r"|\\\\[A-Za-z]"
    r"|\bfile://(?:/[^\s,;)\]\"']+|host/[^\s,;)\]\"']+)"
    r"|(?<![\w])~/(?:[^\s,;)\]\"']+)"
    r"|(?<![\w])~(?![-\w])"
)


def _normalize_text(value: str) -> str:
    if "\x00" in value:
        raise TaskInitiationContractError("invalid_schema", "contains_nul")
    return re.sub(r"\s+", " ", value).strip()


def _require_normalized(value: Any, field: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise TaskInitiationContractError("invalid_schema", field)
    text = _normalize_text(value)
    if not text or len(text) > max_len:
        raise TaskInitiationContractError("invalid_schema", field)
    return text


def _require_optional_normalized(value: Any, field: str, max_len: int) -> str | None:
    if value is None:
        return None
    return _require_normalized(value, field, max_len)


def _require_str(value: Any, field: str, max_len: int | None = None) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise TaskInitiationContractError("invalid_schema", field)
    if max_len is not None and len(value) > max_len:
        raise TaskInitiationContractError("invalid_schema", field)
    return value


def _require_nonempty_str(value: Any, field: str, max_len: int | None = None) -> str:
    text = _require_str(value, field, max_len)
    if not text.strip():
        raise TaskInitiationContractError("invalid_schema", field)
    return text


def _require_epoch(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise TaskInitiationContractError("invalid_schema", field)
    return value


def _require_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise TaskInitiationContractError("invalid_schema", field)
    return value


def _require_nonnegative_int(value: Any, field: str) -> int:
    """Like _require_int but allows zero (value >= 0)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TaskInitiationContractError("invalid_schema", field)
    return value


def _policy_nonnegative_int(
    policy: Mapping[str, Any] | None,
    key: str,
    default: int,
) -> int:
    """Extract a policy integer that may be zero (>= 0)."""
    value = default if policy is None else policy.get(key, default)
    return _require_nonnegative_int(value, f"policy.{key}")


def _require_sha256(value: Any, field: str) -> str:
    text = _require_str(value, field, 64)
    if not _SHA256_RE.fullmatch(text):
        raise TaskInitiationContractError("invalid_schema", field)
    return text


def _require_enum(value: Any, field: str, allowed: frozenset[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise TaskInitiationContractError("invalid_schema", field)
    return value


def _require_literal(value: Any, field: str, literal: str) -> str:
    if value != literal:
        raise TaskInitiationContractError("invalid_schema", field)
    return literal


def _require_dict(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TaskInitiationContractError("invalid_schema", field)
    return dict(value)


def _require_list(value: Any, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise TaskInitiationContractError("invalid_schema", field)
    return list(value)


def _require_uuid4(value: Any, field: str) -> str:
    text = _require_str(value, field)
    if not _UUID4_RE.fullmatch(text):
        raise TaskInitiationContractError("invalid_id", field)
    return text


def _require_ordered(
    earlier: int, later: int, field: str, *, allow_equal: bool = True
) -> None:
    if later < earlier or (not allow_equal and later == earlier):
        raise TaskInitiationContractError("invalid_timestamp", field)


def _check_unknown_fields(
    value: Mapping[str, Any], known: frozenset[str], *, prefix: str = ""
) -> None:
    for key in value:
        if key not in known:
            field = f"{prefix}.{key}" if prefix else str(key)
            raise TaskInitiationContractError("invalid_schema", field)


def _policy_int(
    policy: Mapping[str, Any] | None,
    key: str,
    default: int,
) -> int:
    value = default if policy is None else policy.get(key, default)
    return _require_int(value, f"policy.{key}")


def _check_future_timestamp(
    epoch: int,
    *,
    received_at_epoch: int,
    max_future_skew_seconds: int,
    field: str,
) -> None:
    if epoch > received_at_epoch + max_future_skew_seconds:
        raise TaskInitiationContractError("invalid_timestamp", field)


def _reject_absolute_paths(value: Any, field: str) -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            _reject_absolute_paths(child, f"{field}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_absolute_paths(child, f"{field}[{index}]")
    elif isinstance(value, str) and _ABSOLUTE_PATH_RE.search(value):
        raise TaskInitiationContractError("privacy_rejected", field)


# ---------------------------------------------------------------------------
# Public structural validators
# ---------------------------------------------------------------------------


def _validate_inline_task_ref(raw: Mapping[str, Any]) -> dict[str, Any]:
    value = dict(raw)
    _check_unknown_fields(value, frozenset({"source", "ref"}), prefix="task_ref")
    source = _require_enum(value.get("source"), "task_ref.source", TASK_REF_SOURCES)
    ref = _require_str(value.get("ref"), "task_ref.ref", 500)
    if ref.startswith("/") or not _TASK_REF_RE.fullmatch(ref):
        raise TaskInitiationContractError("invalid_schema", "task_ref.ref")
    for segment in ref.split("/"):
        if segment in {".", ".."} or "\\" in segment or "\x00" in segment:
            raise TaskInitiationContractError("invalid_schema", "task_ref.ref")
    return {"source": source, "ref": ref}


def validate_stuck_event(
    value: Mapping[str, Any],
    *,
    now_epoch: int | None = None,
    max_future_skew_seconds: int | None = None,
) -> dict[str, Any]:
    """Validate Stuck structure; optionally apply ingress clock-skew policy."""
    v = dict(value)
    _check_unknown_fields(v, frozenset({
        "schema_version",
        "event_id",
        "source",
        "occurred_at_epoch",
        "task_ref",
        "task_description",
    }))
    _require_literal(v.get("schema_version"), "schema_version", SCHEMA_STUCK)
    event_id = _require_uuid4(v.get("event_id"), "event_id")
    _require_literal(v.get("source"), "source", "tasker")
    occurred = _require_epoch(v.get("occurred_at_epoch"), "occurred_at_epoch")
    if now_epoch is not None:
        skew = _MAX_FUTURE_CLOCK_SKEW_SECONDS if max_future_skew_seconds is None else _require_nonnegative_int(max_future_skew_seconds, "max_future_skew_seconds")
        _check_future_timestamp(
            occurred,
            received_at_epoch=now_epoch,
            max_future_skew_seconds=skew,
            field="occurred_at_epoch",
        )
    task_ref_raw = v.get("task_ref")
    task_ref = None if task_ref_raw is None else _validate_inline_task_ref(
        _require_dict(task_ref_raw, "task_ref")
    )
    task_description = _require_optional_normalized(
        v.get("task_description"), "task_description", 500
    )
    return {
        "schema_version": SCHEMA_STUCK,
        "event_id": event_id,
        "source": "tasker",
        "occurred_at_epoch": occurred,
        "task_ref": task_ref,
        "task_description": task_description,
    }


def _validate_blocker(raw: Mapping[str, Any], *, prefix: str) -> dict[str, Any]:
    value = dict(raw)
    _check_unknown_fields(value, frozenset({"category", "summary"}), prefix=prefix)
    return {
        "category": _require_enum(
            value.get("category"), f"{prefix}.category", BLOCKER_CATEGORIES
        ),
        "summary": _require_normalized(
            value.get("summary"), f"{prefix}.summary", 300
        ),
    }


def _validate_tiny_start(raw: Mapping[str, Any], *, prefix: str) -> dict[str, Any]:
    value = dict(raw)
    _check_unknown_fields(
        value,
        frozenset({"kind", "instruction", "estimated_minutes", "completion_signal"}),
        prefix=prefix,
    )
    return {
        "kind": _require_enum(value.get("kind"), f"{prefix}.kind", TINY_START_KINDS),
        "instruction": _require_normalized(
            value.get("instruction"), f"{prefix}.instruction", 300
        ),
        "estimated_minutes": _require_int(
            value.get("estimated_minutes"), f"{prefix}.estimated_minutes"
        ),
        "completion_signal": _require_normalized(
            value.get("completion_signal"), f"{prefix}.completion_signal", 200
        ),
    }


def validate_card(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate immutable Card structure; trial caps are a separate policy gate."""
    v = dict(value)
    _check_unknown_fields(v, frozenset({
        "schema_version",
        "card_id",
        "interaction_id",
        "revision",
        "issued_at_epoch",
        "expires_at_epoch",
        "title",
        "task_label",
        "blocker",
        "tiny_start",
        "start_countdown_seconds",
        "actions",
        "dismiss_action",
    }))
    _require_literal(v.get("schema_version"), "schema_version", SCHEMA_CARD)
    issued = _require_epoch(v.get("issued_at_epoch"), "issued_at_epoch")
    expires = _require_epoch(v.get("expires_at_epoch"), "expires_at_epoch")
    _require_ordered(issued, expires, "expires_at_epoch", allow_equal=False)

    blocker = _validate_blocker(_require_dict(v.get("blocker"), "blocker"), prefix="blocker")
    tiny_start = _validate_tiny_start(
        _require_dict(v.get("tiny_start"), "tiny_start"), prefix="tiny_start"
    )

    actions_raw = _require_list(v.get("actions"), "actions")
    if len(actions_raw) != len(CARD_BUTTONS):
        raise TaskInitiationContractError("invalid_schema", "actions")
    actions: list[dict[str, str]] = []
    for index, expected in enumerate(CARD_BUTTONS):
        raw = _require_dict(actions_raw[index], f"actions[{index}]")
        _check_unknown_fields(raw, frozenset({"id", "label"}), prefix=f"actions[{index}]")
        if raw.get("id") != expected["id"] or raw.get("label") != expected["label"]:
            raise TaskInitiationContractError("invalid_schema", f"actions[{index}]")
        actions.append(dict(expected))

    _require_literal(v.get("dismiss_action"), "dismiss_action", "dismiss")
    return {
        "schema_version": SCHEMA_CARD,
        "card_id": _require_uuid4(v.get("card_id"), "card_id"),
        "interaction_id": _require_uuid4(v.get("interaction_id"), "interaction_id"),
        "revision": _require_int(v.get("revision"), "revision"),
        "issued_at_epoch": issued,
        "expires_at_epoch": expires,
        "title": _require_normalized(v.get("title"), "title", 120),
        "task_label": _require_normalized(v.get("task_label"), "task_label", 500),
        "blocker": blocker,
        "tiny_start": tiny_start,
        "start_countdown_seconds": _require_int(
            v.get("start_countdown_seconds"), "start_countdown_seconds"
        ),
        "actions": actions,
        "dismiss_action": "dismiss",
    }


def _validate_card_policy(
    card: Mapping[str, Any], *, policy: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    validated = validate_card(card)
    cap = _policy_int(policy, "start_countdown_seconds_cap", _START_COUNTDOWN_SECONDS_CAP)
    if validated["start_countdown_seconds"] > cap:
        raise TaskInitiationContractError("policy_rejected", "start_countdown_seconds")
    return validated


def validate_response(
    value: Mapping[str, Any],
    *,
    now_epoch: int | None = None,
    max_future_skew_seconds: int | None = None,
) -> dict[str, Any]:
    """Validate Response structure; optionally apply ingress clock-skew policy."""
    v = dict(value)
    _check_unknown_fields(v, frozenset({
        "schema_version",
        "response_id",
        "card_id",
        "action",
        "detail",
        "occurred_at_epoch",
    }), prefix="response")
    schema = _require_literal(v.get("schema_version"), "response.schema_version", SCHEMA_RESPONSE)
    response_id = _require_uuid4(v.get("response_id"), "response.response_id")
    card_id = _require_str(v.get("card_id"), "response.card_id")
    action = _require_enum(v.get("action"), "response.action", RESPONSE_ACTIONS)
    detail = _require_optional_normalized(v.get("detail"), "response.detail", 500)
    if action in {"shrink", "blocked"}:
        if not detail:
            raise TaskInitiationContractError("invalid_schema", "response.detail")
    elif detail is not None:
        raise TaskInitiationContractError("invalid_schema", "response.detail")
    occurred = _require_epoch(v.get("occurred_at_epoch"), "response.occurred_at_epoch")
    if now_epoch is not None:
        skew = _MAX_FUTURE_CLOCK_SKEW_SECONDS if max_future_skew_seconds is None else _require_nonnegative_int(max_future_skew_seconds, "max_future_skew_seconds")
        _check_future_timestamp(
            occurred, received_at_epoch=now_epoch,
            max_future_skew_seconds=skew, field="response.occurred_at_epoch",
        )
    return {
        "schema_version": schema,
        "response_id": response_id,
        "card_id": card_id,
        "action": action,
        "detail": detail,
        "occurred_at_epoch": occurred,
    }




def _enforce_max_items(items: list[Any], limit: int, field: str) -> None:
    if len(items) > limit:
        raise TaskInitiationContractError("policy_rejected", field)

def _context_policy(policy: Mapping[str, Any] | None) -> dict[str, int]:
    return {
        "max_recent_interactions": _policy_int(policy, "max_recent_interactions", 10),
        "max_helper_material": _policy_int(policy, "max_helper_material", 5),
        "max_helper_excerpt_chars": _policy_int(policy, "max_helper_excerpt_chars", 2000),
        "max_provenance": _policy_int(policy, "max_provenance", 10),
        "max_omissions": _policy_int(policy, "max_omissions", 20),
    }

def _validate_disclosed_facts(
    raw: Mapping[str, Any], *, policy: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    limits = _context_policy(policy)
    if not isinstance(raw, dict):
        raise TaskInitiationContractError("invalid_schema", "disclosed_facts")
    required_keys = frozenset({
        "task", "followup", "project_summary", "session_capsule",
        "recent_interactions", "helper_material",
    })
    for key in required_keys:
        if key not in raw:
            raise TaskInitiationContractError("invalid_schema", f"disclosed_facts.{key}")
    value = dict(raw)
    _check_unknown_fields(value, required_keys, prefix="disclosed_facts")

    task_raw = _require_dict(value.get("task"), "disclosed_facts.task")
    _check_unknown_fields(task_raw, frozenset({"label"}), prefix="disclosed_facts.task")
    task = {"label": _require_normalized(
        task_raw.get("label"), "disclosed_facts.task.label", 500
    )}

    followup = None
    if value.get("followup") is not None:
        raw_followup = _require_dict(value["followup"], "disclosed_facts.followup")
        _check_unknown_fields(
            raw_followup,
            frozenset({"action", "detail", "prior_tiny_start"}),
            prefix="disclosed_facts.followup",
        )
        followup = {
            "action": _require_enum(
                raw_followup.get("action"),
                "disclosed_facts.followup.action",
                frozenset({"shrink", "blocked"}),
            ),
            "detail": _require_optional_normalized(
                raw_followup.get("detail"), "disclosed_facts.followup.detail", 500
            ),
            "prior_tiny_start": _require_normalized(
                raw_followup.get("prior_tiny_start"),
                "disclosed_facts.followup.prior_tiny_start",
                300,
            ),
        }

    project_summary = None
    if value.get("project_summary") is not None:
        raw_project = _require_dict(
            value["project_summary"], "disclosed_facts.project_summary"
        )
        _check_unknown_fields(
            raw_project,
            frozenset({"title", "summary"}),
            prefix="disclosed_facts.project_summary",
        )
        project_summary = {
            "title": _require_normalized(
                raw_project.get("title"), "disclosed_facts.project_summary.title", 200
            ),
            "summary": _require_normalized(
                raw_project.get("summary"),
                "disclosed_facts.project_summary.summary",
                1000,
            ),
        }

    session_capsule = None
    if value.get("session_capsule") is not None:
        raw_session = _require_dict(
            value["session_capsule"], "disclosed_facts.session_capsule"
        )
        _check_unknown_fields(
            raw_session,
            frozenset({"summary", "ended_at_epoch"}),
            prefix="disclosed_facts.session_capsule",
        )
        session_capsule = {
            "summary": _require_normalized(
                raw_session.get("summary"),
                "disclosed_facts.session_capsule.summary",
                1000,
            ),
            "ended_at_epoch": _require_epoch(
                raw_session.get("ended_at_epoch"),
                "disclosed_facts.session_capsule.ended_at_epoch",
            ),
        }

    recent_raw = value.get("recent_interactions")
    if not isinstance(recent_raw, list):
        raise TaskInitiationContractError("invalid_schema", "disclosed_facts.recent_interactions")
    _enforce_max_items(
        recent_raw,
        limits["max_recent_interactions"],
        "disclosed_facts.recent_interactions",
    )
    recent_interactions: list[dict[str, Any]] = []
    for index, item in enumerate(recent_raw):
        raw_item = _require_dict(
            item, f"disclosed_facts.recent_interactions[{index}]"
        )
        prefix = f"disclosed_facts.recent_interactions[{index}]"
        _check_unknown_fields(
            raw_item,
            frozenset({"user_action", "terminal_status", "resolution_reason", "occurred_at_epoch"}),
            prefix=prefix,
        )
        action = raw_item.get("user_action")
        if action is not None:
            action = _require_enum(action, f"{prefix}.user_action", RESPONSE_ACTIONS)
        recent_interactions.append({
            "user_action": action,
            "terminal_status": _require_enum(
                raw_item.get("terminal_status"),
                f"{prefix}.terminal_status",
                TERMINAL_STATUSES,
            ),
            "resolution_reason": _require_normalized(
                raw_item.get("resolution_reason"), f"{prefix}.resolution_reason", 120
            ),
            "occurred_at_epoch": _require_epoch(
                raw_item.get("occurred_at_epoch"), f"{prefix}.occurred_at_epoch"
            ),
        })

    helper_raw = value.get("helper_material")
    if not isinstance(helper_raw, list):
        raise TaskInitiationContractError("invalid_schema", "disclosed_facts.helper_material")
    _enforce_max_items(
        helper_raw, limits["max_helper_material"], "disclosed_facts.helper_material"
    )
    helper_material: list[dict[str, Any]] = []
    for index, item in enumerate(helper_raw):
        raw_item = _require_dict(item, f"disclosed_facts.helper_material[{index}]")
        prefix = f"disclosed_facts.helper_material[{index}]"
        _check_unknown_fields(raw_item, frozenset({"label", "excerpt"}), prefix=prefix)
        helper_material.append({
            "label": _require_normalized(raw_item.get("label"), f"{prefix}.label", 200),
            "excerpt": _require_normalized(
                raw_item.get("excerpt"),
                f"{prefix}.excerpt",
                limits["max_helper_excerpt_chars"],
            ),
        })

    return {
        "task": task,
        "followup": followup,
        "project_summary": project_summary,
        "session_capsule": session_capsule,
        "recent_interactions": recent_interactions,
        "helper_material": helper_material,
    }


def _validate_provenance(
    raw: list[Any], *, policy: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    limits = _context_policy(policy)
    _enforce_max_items(raw, limits["max_provenance"], "provenance")
    result: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        value = _require_dict(item, f"provenance[{index}]")
        prefix = f"provenance[{index}]"
        _check_unknown_fields(
            value,
            frozenset({"category", "source_ref_sha256", "observed_at_epoch", "fresh_until_epoch"}),
            prefix=prefix,
        )
        observed = _require_epoch(value.get("observed_at_epoch"), f"{prefix}.observed_at_epoch")
        fresh = _require_epoch(value.get("fresh_until_epoch"), f"{prefix}.fresh_until_epoch")
        _require_ordered(observed, fresh, f"{prefix}.fresh_until_epoch")
        result.append({
            "category": _require_enum(
                value.get("category"), f"{prefix}.category", PROVENANCE_CATEGORIES
            ),
            "source_ref_sha256": _require_sha256(
                value.get("source_ref_sha256"), f"{prefix}.source_ref_sha256"
            ),
            "observed_at_epoch": observed,
            "fresh_until_epoch": fresh,
        })
    return result


def api_payload_from_context(
    manifest: Mapping[str, Any], *, policy: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Return the exact allowlisted semantic payload sent to the model.

    This function is deliberately safe when called with an unvalidated raw
    manifest: nested objects are reconstructed through the same strict
    allowlist validator used by :func:`validate_context`, rather than copied
    wholesale.  Local audit metadata therefore cannot leak through an unknown
    nested key.
    """

    facts = manifest.get("disclosed_facts", {})
    normalized = _validate_disclosed_facts(
        _require_dict(facts, "disclosed_facts"), policy=policy
    )
    payload: dict[str, Any] = {}
    for key in (
        "task",
        "followup",
        "project_summary",
        "session_capsule",
        "recent_interactions",
        "helper_material",
    ):
        value = normalized.get(key)
        if value is not None:
            payload[key] = copy.deepcopy(value)
    _reject_absolute_paths(payload, "disclosed_facts")
    return payload


def validate_context(
    value: Mapping[str, Any], *, policy: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Validate local disclosure manifest and verify the model-content hash."""
    v = dict(value)
    _check_unknown_fields(v, frozenset({
        "schema_version",
        "context_id",
        "interaction_id",
        "revision",
        "task_fingerprint",
        "policy_version",
        "generated_at_epoch",
        "expires_at_epoch",
        "privacy_class",
        "disclosed_facts",
        "provenance",
        "omissions",
        "model_content_sha256",
    }))
    _require_literal(v.get("schema_version"), "schema_version", SCHEMA_CONTEXT)
    generated = _require_epoch(v.get("generated_at_epoch"), "generated_at_epoch")
    expires = _require_epoch(v.get("expires_at_epoch"), "expires_at_epoch")
    _require_ordered(generated, expires, "expires_at_epoch", allow_equal=False)
    disclosed = _validate_disclosed_facts(
        _require_dict(v.get("disclosed_facts"), "disclosed_facts"), policy=policy
    )
    provenance = _validate_provenance(
        _require_list(v.get("provenance"), "provenance"), policy=policy
    )
    limits = _context_policy(policy)
    omission_raw = _require_list(v.get("omissions"), "omissions")
    _enforce_max_items(omission_raw, limits["max_omissions"], "omissions")
    omissions: list[str] = []
    for item in omission_raw:
        code = _require_enum(item, "omissions", OMISSION_CODES)
        if code in omissions:
            raise TaskInitiationContractError("invalid_schema", "omissions")
        omissions.append(code)
    omissions.sort()

    normalized = {
        "schema_version": SCHEMA_CONTEXT,
        "context_id": _require_uuid4(v.get("context_id"), "context_id"),
        "interaction_id": _require_uuid4(v.get("interaction_id"), "interaction_id"),
        "revision": _require_int(v.get("revision"), "revision"),
        "task_fingerprint": _require_sha256(v.get("task_fingerprint"), "task_fingerprint"),
        "policy_version": _require_nonempty_str(
            v.get("policy_version"), "policy_version", 200
        ),
        "generated_at_epoch": generated,
        "expires_at_epoch": expires,
        "privacy_class": _require_literal(
            v.get("privacy_class"), "privacy_class", "sensitive_personal"
        ),
        "disclosed_facts": disclosed,
        "provenance": provenance,
        "omissions": omissions,
        "model_content_sha256": _require_sha256(
            v.get("model_content_sha256"), "model_content_sha256"
        ),
    }
    expected_hash = _payload_sha256(api_payload_from_context(normalized, policy=policy))
    if normalized["model_content_sha256"] != expected_hash:
        raise TaskInitiationContractError("content_hash_mismatch", "model_content_sha256")
    return normalized


def _reject_forbidden_fields(value: Any, field: str) -> None:
    if contains_direct_execution(
        value,
        fields=_TI_FORBIDDEN_FIELDS,
        ignore_empty_dict=True,
    ):
        raise TaskInitiationContractError("proposal_unsafe", field)


def validate_proposal(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate semantic-only model/deterministic proposal output."""
    v = dict(value)
    _check_unknown_fields(v, frozenset({"schema_version", "blocker", "tiny_start"}))
    _require_literal(v.get("schema_version"), "schema_version", SCHEMA_PROPOSAL)
    blocker_raw = _require_dict(v.get("blocker"), "blocker")
    tiny_raw = _require_dict(v.get("tiny_start"), "tiny_start")
    _reject_forbidden_fields(blocker_raw, "blocker")
    _reject_forbidden_fields(tiny_raw, "tiny_start")
    return {
        "schema_version": SCHEMA_PROPOSAL,
        "blocker": _validate_blocker(blocker_raw, prefix="blocker"),
        "tiny_start": _validate_tiny_start(tiny_raw, prefix="tiny_start"),
    }


def _validate_proposal_policy(
    proposal: Mapping[str, Any], *, policy: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    validated = validate_proposal(proposal)
    cap = _policy_int(policy, "tiny_start_minutes_cap", _TINY_START_MINUTES_CAP)
    if validated["tiny_start"]["estimated_minutes"] > cap:
        raise TaskInitiationContractError(
            "policy_rejected", "tiny_start.estimated_minutes"
        )
    return validated


def validate_card_receipt(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate provisional notification-posted evidence."""
    v = dict(value)
    _check_unknown_fields(
        v, frozenset({"schema_version", "receipt_id", "card_id", "posted_at_epoch"})
    )
    _require_literal(v.get("schema_version"), "schema_version", _SCHEMA_CARD_RECEIPT)
    return {
        "schema_version": _SCHEMA_CARD_RECEIPT,
        "receipt_id": _require_uuid4(v.get("receipt_id"), "receipt_id"),
        "card_id": _require_uuid4(v.get("card_id"), "card_id"),
        "posted_at_epoch": _require_epoch(v.get("posted_at_epoch"), "posted_at_epoch"),
    }


# ---------------------------------------------------------------------------
# Transitional reducer compatibility exports
# ---------------------------------------------------------------------------

_REDUCER_COMPAT_EXPORTS = frozenset({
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


def __getattr__(name: str) -> Any:
    """Lazily expose reducer-owned names for compatibility during extraction."""
    if name in _REDUCER_COMPAT_EXPORTS:
        from ai_system import task_initiation_reducer as reducer

        return getattr(reducer, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | _REDUCER_COMPAT_EXPORTS)

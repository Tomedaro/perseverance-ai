"""Pure task-initiation resolution and aggregate lifecycle reducer.

Owns task resolution/fingerprinting and deterministic private aggregate
transitions.  It has no I/O, database, transport, clock, ID generation, or
provider behavior.  Boundary validation remains owned by
``task_initiation_contracts``; compatibility attributes remain available from
that module during the refactor.
"""

from __future__ import annotations

import copy
from typing import Any, Literal, Mapping

from ai_system.task_initiation_codec import (
    payload_sha256 as _payload_sha256,
    sha256_hex as _sha256,
)
from ai_system.task_initiation_contracts import (
    TaskInitiationContractError,
    _MAX_CARD_REVISIONS,
    _MAX_FUTURE_CLOCK_SKEW_SECONDS,
    _OBSERVATION_SECONDS,
    _SHA256_RE,
    _STUCK_TTL_SECONDS,
    _check_future_timestamp,
    _normalize_text,
    _policy_int,
    _policy_nonnegative_int,
    _require_epoch,
    _require_normalized,
    _validate_card_policy,
    _validate_proposal_policy,
    validate_card_receipt,
    validate_context,
    validate_response,
    validate_stuck_event,
)

# ---------------------------------------------------------------------------
# Task resolution and identity
# ---------------------------------------------------------------------------



def resolve_task(
    stuck: Mapping[str, Any],
    session: Mapping[str, Any] | None = None,
    lookup: Any = None,
) -> dict[str, Any]:
    s = dict(stuck)
    task_ref = s.get("task_ref")
    if task_ref is not None:
        if lookup is None:
            raise TaskInitiationContractError("explicit_task_missing", "task_ref")
        result = lookup(task_ref["ref"])
        if result is None:
            raise TaskInitiationContractError("explicit_task_missing", "task_ref")
        if not isinstance(result, dict):
            raise TaskInitiationContractError("explicit_task_invalid", "task_ref")
        label = result.get("label")
        revision = result.get("revision")
        if not isinstance(label, str) or not label.strip():
            raise TaskInitiationContractError("explicit_task_invalid", "task_ref")
        if not isinstance(revision, str) or not _SHA256_RE.fullmatch(revision):
            raise TaskInitiationContractError("explicit_task_invalid", "task_ref")
        return {
            "source": "explicit_task_ref",
            "task_ref": task_ref["ref"],
            "label": _normalize_text(label),
            "source_revision": revision,
        }
    if session is not None:
        session_value = dict(session)
        if (
            session_value.get("status") == "active"
            and session_value.get("session_id")
            and session_value.get("task")
        ):
            label = _normalize_text(str(session_value["task"]))
            if label:
                return {
                    "source": "active_session",
                    "session_id": str(session_value["session_id"]),
                    "label": label,
                }
    description = s.get("task_description")
    if isinstance(description, str) and description.strip():
        return {"source": "fallback_description", "label": _normalize_text(description)}
    raise TaskInitiationContractError("task_unresolved", "task_ref")


def task_fingerprint(resolved_task: Mapping[str, Any]) -> str:
    task = dict(resolved_task)
    source = task.get("source")
    if source == "explicit_task_ref":
        material = (
            f"tasknotes\x00{task.get('task_ref', '')}\x00"
            f"{task.get('source_revision', '')}"
        )
    elif source == "active_session":
        material = (
            f"active_session\x00{task.get('session_id', '')}\x00{task.get('label', '')}"
        )
    elif source == "fallback_description":
        material = f"fallback_description\x00{task.get('label', '')}"
    else:
        raise TaskInitiationContractError("task_unresolved", "task_ref")
    return _sha256(material.encode("utf-8"))


# ---------------------------------------------------------------------------
# Private aggregate reducer and replay reservations
# ---------------------------------------------------------------------------


def _reservation_key(kind: str, message_id: str) -> str:
    return f"{kind}:{message_id}"


def _reserve_message(
    state: Mapping[str, Any],
    *,
    kind: str,
    message_id: str,
    payload: Mapping[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Reserve an ID/payload pair. Return (new_state, exact_replay)."""
    key = _reservation_key(kind, message_id)
    payload_hash = _payload_sha256(payload)
    reservations = dict(state.get("message_reservations", {}))
    previous = reservations.get(key)
    if previous is not None:
        if previous != payload_hash:
            raise TaskInitiationContractError("idempotency_conflict", message_id)
        return dict(state), True
    reservations[key] = payload_hash
    result = copy.deepcopy(dict(state))
    result["message_reservations"] = reservations
    return result, False


def _require_phase(state: Mapping[str, Any], *allowed: str) -> None:
    if state.get("phase") not in allowed:
        raise TaskInitiationContractError("invalid_transition", "phase")


def _require_pre_card_deadline(state: Mapping[str, Any], *, now_epoch: int) -> None:
    """Reject work that tries to advance an expired pre-Card request."""

    if not state.get("has_published_card") and now_epoch >= state.get(
        "request_expires_at_epoch", 0
    ):
        raise TaskInitiationContractError("expired", "stuck")


def _resolved_task_label(resolved_task: Mapping[str, Any]) -> str:
    return _require_normalized(resolved_task.get("label"), "resolved_task.label", 500)


def _earliest_epoch(current: Any, candidate: int) -> int:
    if current is None:
        return candidate
    existing = _require_epoch(current, "aggregate_epoch")
    return min(existing, candidate)


def _ingest_stuck(
    existing_state: Mapping[str, Any] | None,
    stuck: Mapping[str, Any],
    *,
    received_at_epoch: int,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    validated = validate_stuck_event(stuck)
    if existing_state is not None:
        state, replay = _reserve_message(
            existing_state,
            kind="stuck",
            message_id=validated["event_id"],
            payload=validated,
        )
        if replay:
            return dict(existing_state)
        raise TaskInitiationContractError("idempotency_conflict", "event_id")
    return _new_interaction(
        validated, received_at_epoch=received_at_epoch, policy=dict(policy or {})
    )


def _new_interaction(
    stuck: Mapping[str, Any],
    *,
    received_at_epoch: int,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    validated = validate_stuck_event(stuck)
    received_at_epoch = _require_epoch(received_at_epoch, "received_at_epoch")
    skew = _policy_nonnegative_int(policy, "max_future_skew_seconds", _MAX_FUTURE_CLOCK_SKEW_SECONDS)
    _check_future_timestamp(
        validated["occurred_at_epoch"],
        received_at_epoch=received_at_epoch,
        max_future_skew_seconds=skew,
        field="occurred_at_epoch",
    )
    ttl = _policy_int(policy, "stuck_ttl_seconds", _STUCK_TTL_SECONDS)
    expires = validated["occurred_at_epoch"] + ttl
    if received_at_epoch >= expires:
        raise TaskInitiationContractError("expired", "stuck")
    state: dict[str, Any] = {
        "interaction_id": None,
        "event_id": validated["event_id"],
        "phase": "queued",
        "terminal_status": None,
        "resolution_reason": None,
        "resolved_task": None,
        "task_fingerprint": None,
        "current_revision": None,
        "revisions": [],
        "accepted_responses": [],
        "request_occurred_at_epoch": validated["occurred_at_epoch"],
        "request_received_at_epoch": received_at_epoch,
        "request_expires_at_epoch": expires,
        "has_published_card": False,
        "actionable_surface_proven_by_epoch": None,
        "first_response_at_epoch": None,
        "first_response_received_at_epoch": None,
        "start_at_epoch": None,
        "start_received_at_epoch": None,
        "observation_due_at_epoch": None,
        "terminal_at_epoch": None,
        "evidence_issues": set(),
        "state_version": 1,
        "latest_error": None,
        "message_reservations": {},
    }
    reserved, replay = _reserve_message(
        state,
        kind="stuck",
        message_id=validated["event_id"],
        payload=validated,
    )
    assert not replay
    return reserved


def _attach_resolved_task(
    state: Mapping[str, Any],
    resolved_task: Mapping[str, Any],
    *,
    now_epoch: int,
) -> dict[str, Any]:
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        raise TaskInitiationContractError("terminal_immutable", "state")
    if now_epoch < state.get("request_received_at_epoch", 0):
        raise TaskInitiationContractError("invalid_timestamp", "now_epoch")
    _require_phase(state, "queued", "resolving_task")
    _require_pre_card_deadline(state, now_epoch=now_epoch)
    fingerprint = task_fingerprint(resolved_task)
    existing = state.get("task_fingerprint")
    if existing is not None and existing != fingerprint:
        return _supersede_task_changed(state, now_epoch=now_epoch)
    result = copy.deepcopy(dict(state))
    result["resolved_task"] = copy.deepcopy(dict(resolved_task))
    result["task_fingerprint"] = fingerprint
    result["phase"] = "preparing"
    result["state_version"] += 1
    return result


def _supersede_task_changed(
    state: Mapping[str, Any], *, now_epoch: int
) -> dict[str, Any]:
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    result = copy.deepcopy(dict(state))
    if result.get("terminal_status") is None:
        result["terminal_status"] = "superseded"
        result["resolution_reason"] = "task_changed"
        result["terminal_at_epoch"] = now_epoch
        result["state_version"] += 1
    return result


def _verify_task_at_gate(
    state: Mapping[str, Any],
    resolved_task: Mapping[str, Any],
    *,
    gate: Literal["context", "card", "response"],
    now_epoch: int,
) -> dict[str, Any]:
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        return dict(state)
    expected = state.get("task_fingerprint")
    if expected is None:
        raise TaskInitiationContractError("task_unresolved", gate)
    actual = task_fingerprint(resolved_task)
    if actual != expected:
        return _supersede_task_changed(state, now_epoch=now_epoch)
    return dict(state)


def _record_context_prepared(
    state: Mapping[str, Any],
    context: Mapping[str, Any],
    resolved_task: Mapping[str, Any],
    *,
    now_epoch: int,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        raise TaskInitiationContractError("terminal_immutable", "state")
    _require_phase(state, "preparing")
    _require_pre_card_deadline(state, now_epoch=now_epoch)
    if state.get("prepared_context_id") is not None:
        raise TaskInitiationContractError("context_already_prepared", "context_id")
    checked = _verify_task_at_gate(
        state, resolved_task, gate="context", now_epoch=now_epoch
    )
    if checked.get("terminal_status") is not None:
        return checked
    validated = validate_context(context, policy=policy)
    if validated["task_fingerprint"] != checked["task_fingerprint"]:
        return _supersede_task_changed(checked, now_epoch=now_epoch)
    if validated["generated_at_epoch"] > now_epoch:
        raise TaskInitiationContractError("invalid_timestamp", "generated_at_epoch")
    if validated["generated_at_epoch"] < checked.get("request_received_at_epoch", 0):
        raise TaskInitiationContractError("invalid_timestamp", "generated_at_epoch")
    if now_epoch >= validated["expires_at_epoch"]:
        raise TaskInitiationContractError("expired", "context")
    if validated["disclosed_facts"]["task"]["label"] != _resolved_task_label(
        resolved_task
    ):
        raise TaskInitiationContractError("task_mismatch", "disclosed_facts.task.label")
    expected_revision = (checked.get("current_revision") or 0) + 1
    if validated["revision"] != expected_revision:
        raise TaskInitiationContractError("invalid_revision", "revision")
    if checked.get("interaction_id") is not None and (
        validated["interaction_id"] != checked["interaction_id"]
    ):
        raise TaskInitiationContractError("invalid_id", "interaction_id")
    if any(
        revision.get("context_id") == validated["context_id"]
        for revision in checked.get("revisions", [])
    ):
        raise TaskInitiationContractError("duplicate_context", "context_id")
    result = copy.deepcopy(checked)
    if result.get("interaction_id") is None:
        result["interaction_id"] = validated["interaction_id"]
    result["prepared_context_id"] = validated["context_id"]
    result["prepared_context_revision"] = validated["revision"]
    result["prepared_context"] = validated
    result.pop("prepared_proposal", None)
    result.pop("prepared_proposal_sha256", None)
    result.pop("prepared_proposal_revision", None)
    result["state_version"] += 1
    return result


def _record_proposal_validated(
    state: Mapping[str, Any],
    proposal: Mapping[str, Any],
    *,
    now_epoch: int,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Bind one validated semantic proposal to the prepared revision."""

    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        raise TaskInitiationContractError("terminal_immutable", "state")
    _require_phase(state, "preparing")
    _require_pre_card_deadline(state, now_epoch=now_epoch)
    expected_revision = (state.get("current_revision") or 0) + 1
    if state.get("prepared_context_id") is None:
        raise TaskInitiationContractError("context_required", "proposal")
    if state.get("prepared_context_revision") != expected_revision:
        raise TaskInitiationContractError("invalid_revision", "proposal")
    if state.get("prepared_proposal") is not None:
        raise TaskInitiationContractError("proposal_already_prepared", "proposal")
    prepared_context = state.get("prepared_context")
    if not isinstance(prepared_context, Mapping):
        raise TaskInitiationContractError("context_required", "proposal")
    if now_epoch >= prepared_context["expires_at_epoch"]:
        raise TaskInitiationContractError("expired", "context")
    if now_epoch < prepared_context["generated_at_epoch"]:
        raise TaskInitiationContractError("invalid_timestamp", "now_epoch")
    validated = _validate_proposal_policy(proposal, policy=policy)
    result = copy.deepcopy(dict(state))
    result["prepared_proposal"] = validated
    result["prepared_proposal_sha256"] = _payload_sha256(validated)
    result["prepared_proposal_revision"] = expected_revision
    result["prepared_proposal_at_epoch"] = now_epoch
    result["state_version"] += 1
    return result


def _find_revision(
    state: Mapping[str, Any], card_id: str
) -> tuple[int, dict[str, Any]] | None:
    for index, revision in enumerate(state.get("revisions", [])):
        if revision.get("card_id") == card_id:
            return index, revision
    return None


def _current_revision(state: Mapping[str, Any]) -> dict[str, Any] | None:
    current = state.get("current_revision")
    if current is None:
        return None
    for revision in state.get("revisions", []):
        if revision.get("revision") == current:
            return revision
    return None


def _record_card_published(
    state: Mapping[str, Any],
    card: Mapping[str, Any],
    *,
    now_epoch: int,
    resolved_task: Mapping[str, Any],
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        raise TaskInitiationContractError("terminal_immutable", "state")
    _require_phase(state, "preparing")
    _require_pre_card_deadline(state, now_epoch=now_epoch)
    checked = _verify_task_at_gate(
        state, resolved_task, gate="card", now_epoch=now_epoch
    )
    if checked.get("terminal_status") is not None:
        return checked
    validated = _validate_card_policy(card, policy=policy)
    expected_revision = 1 if checked.get("current_revision") is None else checked["current_revision"] + 1
    if checked.get("prepared_context_id") is None:
        raise TaskInitiationContractError("context_required", "card")
    if checked.get("prepared_context_revision") != expected_revision:
        raise TaskInitiationContractError("invalid_revision", "prepared_context")
    if checked.get("prepared_proposal") is None:
        raise TaskInitiationContractError("proposal_required", "card")
    if checked.get("prepared_proposal_revision") != expected_revision:
        raise TaskInitiationContractError("invalid_revision", "prepared_proposal")
    if validated["revision"] != expected_revision:
        raise TaskInitiationContractError("invalid_revision", "revision")
    if checked.get("interaction_id") is not None and (
        validated["interaction_id"] != checked["interaction_id"]
    ):
        raise TaskInitiationContractError("invalid_id", "interaction_id")
    if any(
        revision.get("card_id") == validated["card_id"]
        for revision in checked.get("revisions", [])
    ):
        raise TaskInitiationContractError("duplicate_card", "card_id")
    if any(
        revision.get("revision") == validated["revision"]
        for revision in checked.get("revisions", [])
    ):
        raise TaskInitiationContractError("invalid_revision", "revision")
    if validated["issued_at_epoch"] > now_epoch:
        raise TaskInitiationContractError("invalid_timestamp", "issued_at_epoch")
    if validated["issued_at_epoch"] < checked.get("prepared_proposal_at_epoch", 0):
        raise TaskInitiationContractError("invalid_timestamp", "issued_at_epoch")
    if now_epoch >= validated["expires_at_epoch"]:
        raise TaskInitiationContractError("expired", "card")
    prepared_context = checked.get("prepared_context")
    if not isinstance(prepared_context, Mapping):
        raise TaskInitiationContractError("context_required", "card")
    if now_epoch >= prepared_context["expires_at_epoch"]:
        raise TaskInitiationContractError("expired", "context")
    expected_label = _resolved_task_label(resolved_task)
    if validated["task_label"] != expected_label:
        raise TaskInitiationContractError("task_mismatch", "task_label")
    prepared_proposal = checked["prepared_proposal"]
    if validated["blocker"] != prepared_proposal["blocker"]:
        raise TaskInitiationContractError("proposal_mismatch", "blocker")
    if validated["tiny_start"] != prepared_proposal["tiny_start"]:
        raise TaskInitiationContractError("proposal_mismatch", "tiny_start")

    revision = {
        "revision": validated["revision"],
        "context_id": checked.get("prepared_context_id"),
        "context": copy.deepcopy(dict(prepared_context)),
        "proposal": copy.deepcopy(dict(prepared_proposal)),
        "proposal_sha256": checked.get("prepared_proposal_sha256"),
        "task_fingerprint": checked.get("task_fingerprint"),
        "card_id": validated["card_id"],
        "card": validated,
        "card_issued_at_epoch": validated["issued_at_epoch"],
        "card_expires_at_epoch": validated["expires_at_epoch"],
        "receipt": None,
        "receipt_payload_sha256": None,
        "card_posted_at_epoch": None,
        "response": None,
        "response_payload_sha256": None,
        "delivery_evidence": "none",
        "delivery_occurred_at_epoch": None,
        "evidence_issues": set(),
    }
    result = copy.deepcopy(checked)
    result["revisions"].append(revision)
    result["interaction_id"] = validated["interaction_id"]
    result["current_revision"] = validated["revision"]
    result["has_published_card"] = True
    result["phase"] = "awaiting_response"
    for key in (
        "prepared_context_id",
        "prepared_context_revision",
        "prepared_context",
        "prepared_proposal",
        "prepared_proposal_sha256",
        "prepared_proposal_revision",
        "prepared_proposal_at_epoch",
    ):
        result.pop(key, None)
    result["state_version"] += 1
    return result


def _record_card_receipt(
    state: Mapping[str, Any],
    receipt: Mapping[str, Any],
    *,
    received_at_epoch: int,
) -> dict[str, Any]:
    received_at_epoch = _require_epoch(received_at_epoch, "received_at_epoch")
    validated = validate_card_receipt(receipt)
    reserved, replay = _reserve_message(
        state,
        kind="receipt",
        message_id=validated["receipt_id"],
        payload=validated,
    )
    if replay:
        return dict(state)
    found = _find_revision(reserved, validated["card_id"])
    if found is None:
        raise TaskInitiationContractError("invalid_id", "card_id")
    index, revision = found
    if received_at_epoch < revision["card_issued_at_epoch"]:
        raise TaskInitiationContractError("invalid_timestamp", "received_at_epoch")
    if revision.get("receipt") is not None:
        raise TaskInitiationContractError("receipt_already_recorded", "card_id")

    posted = validated["posted_at_epoch"]
    consistent = (
        revision["card_issued_at_epoch"] <= posted < revision["card_expires_at_epoch"]
    )
    response = revision.get("response")
    if consistent and response is not None and response.get("occurred_at_epoch_usable"):
        consistent = posted <= response["occurred_at_epoch"]

    result = copy.deepcopy(reserved)
    target = result["revisions"][index]
    target["receipt"] = {
        **validated,
        "received_at_epoch": received_at_epoch,
    }
    target["receipt_payload_sha256"] = _payload_sha256(validated)
    if consistent:
        target["card_posted_at_epoch"] = posted
        if target.get("delivery_evidence") not in {None, "none", "posted"}:
            target["evidence_issues"].add("delivery_evidence_conflict")
            result["evidence_issues"].add("delivery_evidence_conflict")
        # A validated posting receipt is stronger evidence than an earlier
        # adapter attempt result.  It prevents a later no-response expiry from
        # being misclassified as "not posted" while never reopening terminal
        # state.
        target["delivery_evidence"] = "posted"
        target["delivery_occurred_at_epoch"] = posted
    else:
        target["evidence_issues"].add("receipt_timestamp_inconsistent")
        result["evidence_issues"].add("receipt_timestamp_inconsistent")
    result["state_version"] += 1
    return result


def _record_delivery_result(
    state: Mapping[str, Any],
    *,
    card_id: str,
    result: Literal["confirmed_not_posted", "ambiguous"],
    occurred_at_epoch: int,
) -> dict[str, Any]:
    occurred = _require_epoch(occurred_at_epoch, "occurred_at_epoch")
    found = _find_revision(state, card_id)
    if found is None:
        raise TaskInitiationContractError("invalid_id", "card_id")
    index, _ = found
    output = copy.deepcopy(dict(state))
    target = output["revisions"][index]
    if occurred < target["card_issued_at_epoch"]:
        raise TaskInitiationContractError("invalid_timestamp", "occurred_at_epoch")
    if result not in {"confirmed_not_posted", "ambiguous"}:
        raise TaskInitiationContractError("invalid_schema", "result")
    current = target.get("delivery_evidence", "none")
    current_epoch = target.get("delivery_occurred_at_epoch")
    if (
        current == result
        and current_epoch == occurred
    ):
        return dict(state)
    if current == "posted":
        raise TaskInitiationContractError("delivery_evidence_conflict", "card_id")
    if current != "none":
        raise TaskInitiationContractError("delivery_evidence_conflict", "card_id")
    target["delivery_evidence"] = result
    target["delivery_occurred_at_epoch"] = occurred
    output["state_version"] += 1
    return output


def _apply_response(
    state: Mapping[str, Any],
    response: Mapping[str, Any],
    *,
    received_at_epoch: int,
    resolved_task: Mapping[str, Any],
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    received_at_epoch = _require_epoch(received_at_epoch, "received_at_epoch")
    validated = validate_response(response)
    reserved, replay = _reserve_message(
        state,
        kind="response",
        message_id=validated["response_id"],
        payload=validated,
    )
    if replay:
        return dict(state)
    found_before_terminal = _find_revision(reserved, validated["card_id"])
    if found_before_terminal is None:
        raise TaskInitiationContractError("invalid_id", "card_id")
    if found_before_terminal[1].get("response") is not None:
        raise TaskInitiationContractError("card_already_responded", "card_id")
    if state.get("terminal_status") is not None:
        raise TaskInitiationContractError("terminal_immutable", "state")
    _require_phase(state, "awaiting_response")
    checked = _verify_task_at_gate(
        reserved, resolved_task, gate="response", now_epoch=received_at_epoch
    )
    if checked.get("terminal_status") is not None:
        return checked
    found = _find_revision(checked, validated["card_id"])
    if found is None:
        raise TaskInitiationContractError("invalid_id", "card_id")
    index, revision = found
    if received_at_epoch < revision["card_issued_at_epoch"]:
        raise TaskInitiationContractError("invalid_timestamp", "received_at_epoch")
    if revision["revision"] != checked.get("current_revision"):
        raise TaskInitiationContractError("stale_card", "card_id")
    if received_at_epoch >= revision["card_expires_at_epoch"]:
        raise TaskInitiationContractError("expired", "response")

    skew = _policy_nonnegative_int(policy, "max_future_skew_seconds", _MAX_FUTURE_CLOCK_SKEW_SECONDS)
    occurred = validated["occurred_at_epoch"]
    timestamp_consistent = (
        revision["card_issued_at_epoch"] <= occurred < revision["card_expires_at_epoch"]
        and occurred <= received_at_epoch + skew
    )

    result = copy.deepcopy(checked)
    target = result["revisions"][index]
    response_record = {
        **validated,
        "received_at_epoch": received_at_epoch,
        "occurred_at_epoch_usable": timestamp_consistent,
    }
    target["response"] = response_record
    target["response_payload_sha256"] = _payload_sha256(validated)
    if not timestamp_consistent:
        target["evidence_issues"].add("response_timestamp_inconsistent")
        result["evidence_issues"].add("response_timestamp_inconsistent")

    result["accepted_responses"].append({
        "response_id": validated["response_id"],
        "card_id": validated["card_id"],
        "revision": target["revision"],
        "user_action": validated["action"],
        "detail": validated["detail"],
    })
    proven = occurred if timestamp_consistent else received_at_epoch
    result["actionable_surface_proven_by_epoch"] = _earliest_epoch(
        result.get("actionable_surface_proven_by_epoch"), proven
    )
    result["first_response_received_at_epoch"] = _earliest_epoch(
        result.get("first_response_received_at_epoch"), received_at_epoch
    )
    if timestamp_consistent:
        result["first_response_at_epoch"] = _earliest_epoch(
            result.get("first_response_at_epoch"), occurred
        )
    if validated["action"] == "start":
        result["start_received_at_epoch"] = _earliest_epoch(
            result.get("start_received_at_epoch"), received_at_epoch
        )
        if timestamp_consistent:
            result["start_at_epoch"] = _earliest_epoch(
                result.get("start_at_epoch"), occurred
            )

    max_revisions = _policy_int(policy, "max_card_revisions", _MAX_CARD_REVISIONS)
    action = validated["action"]
    if action in {"defer", "dismiss"}:
        result["terminal_status"] = "completed"
        result["resolution_reason"] = "deferred" if action == "defer" else "dismissed"
        result["terminal_at_epoch"] = received_at_epoch
        result["phase"] = "observing"
    elif action in {"shrink", "blocked"}:
        if target["revision"] >= max_revisions:
            result["terminal_status"] = "completed"
            result["resolution_reason"] = (
                "shrink_limit_reached" if action == "shrink" else "blocked_unresolved"
            )
            result["terminal_at_epoch"] = received_at_epoch
            result["phase"] = "observing"
        else:
            result["phase"] = "preparing"
            for key in (
                "prepared_context_id",
                "prepared_context_revision",
                "prepared_context",
                "prepared_proposal",
                "prepared_proposal_sha256",
                "prepared_proposal_revision",
                "prepared_proposal_at_epoch",
            ):
                result.pop(key, None)
    elif action == "start":
        observation = _policy_int(policy, "observation_seconds", _OBSERVATION_SECONDS)
        result["observation_due_at_epoch"] = received_at_epoch + observation
        result["phase"] = "observing"
    result["state_version"] += 1
    return result


def _advance_time(
    state: Mapping[str, Any],
    *,
    now_epoch: int,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    del policy  # reserved for later runtime policy; keeps signature stable for candidate tests
    now_epoch = _require_epoch(now_epoch, "now_epoch")
    if state.get("terminal_status") is not None:
        return dict(state)
    result = copy.deepcopy(dict(state))
    if (
        result.get("phase") == "observing"
        and result.get("observation_due_at_epoch") is not None
        and now_epoch >= result["observation_due_at_epoch"]
    ):
        result["terminal_status"] = "completed"
        result["resolution_reason"] = "start_observation_elapsed"
        result["terminal_at_epoch"] = now_epoch
        result["state_version"] += 1
        return result

    if result.get("phase") == "awaiting_response":
        revision = _current_revision(result)
        if revision is not None and now_epoch >= revision["card_expires_at_epoch"]:
            delivery = revision.get("delivery_evidence", "none")
            if delivery == "confirmed_not_posted":
                result["terminal_status"] = "expired"
                result["resolution_reason"] = "card_not_posted_before_expiry"
            elif delivery == "ambiguous":
                result["terminal_status"] = "failed"
                result["resolution_reason"] = "delivery_ambiguous"
            else:
                result["terminal_status"] = "expired"
                result["resolution_reason"] = "card_expired_without_response"
            result["terminal_at_epoch"] = now_epoch
            result["phase"] = "observing"
            result["state_version"] += 1
            return result

    # Request TTL governs only work before the first Card has been published.
    if (
        not result.get("has_published_card")
        and result.get("phase") in {"queued", "resolving_task", "preparing"}
        and now_epoch >= result["request_expires_at_epoch"]
    ):
        result["terminal_status"] = "expired"
        result["resolution_reason"] = "request_expired"
        result["terminal_at_epoch"] = now_epoch
        result["phase"] = "observing"
        result["state_version"] += 1
    return result

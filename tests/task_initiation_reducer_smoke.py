"""Ownership and compatibility checks for the pure task-initiation reducer."""

from __future__ import annotations

import copy
import hashlib

from ai_system import task_initiation_contracts as contracts
from ai_system import task_initiation_reducer as reducer

import task_initiation_test_support as support

check = support.check

NOW = 1_700_000_000
REDUCER_EXPORTS = (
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
)


print("=== reducer ownership and compatibility ===")
for name in REDUCER_EXPORTS:
    check(f"reducer owns {name}", name in reducer.__dict__)
    check(f"contracts lazily aliases {name}", getattr(contracts, name) is getattr(reducer, name))

check(
    "contracts does not implement task resolution",
    "resolve_task" not in contracts.__dict__,
)
check(
    "contracts does not implement aggregate transitions",
    "_new_interaction" not in contracts.__dict__,
)
check("compatibility names appear in dir(contracts)", set(REDUCER_EXPORTS) <= set(dir(contracts)))


print("=== direct task resolution and identity ===")
stuck = {
    "schema_version": contracts.SCHEMA_STUCK,
    "event_id": "11111111-1111-4111-8111-111111111111",
    "source": "tasker",
    "occurred_at_epoch": NOW,
    "task_ref": {"source": "tasknotes", "ref": "Tasks/paper.md"},
    "task_description": None,
}
revision = hashlib.sha256(b"revision-1").hexdigest()
resolved = reducer.resolve_task(
    stuck,
    lookup=lambda ref: {"label": "Write one sentence", "revision": revision}
    if ref == "Tasks/paper.md"
    else None,
)
check("explicit task resolves directly through reducer", resolved == {
    "source": "explicit_task_ref",
    "task_ref": "Tasks/paper.md",
    "label": "Write one sentence",
    "source_revision": revision,
})
check(
    "task fingerprint is stable through compatibility alias",
    reducer.task_fingerprint(resolved) == contracts.task_fingerprint(resolved),
)

fallback = reducer.resolve_task({
    **stuck,
    "task_ref": None,
    "task_description": "  Draft   paragraph  ",
})
check(
    "fallback resolution retains existing normalization",
    fallback == {"source": "fallback_description", "label": "Draft paragraph"},
)


print("=== direct aggregate transition ===")
validated_stuck = contracts.validate_stuck_event(stuck)
original = copy.deepcopy(validated_stuck)
state = reducer._new_interaction(
    validated_stuck,
    received_at_epoch=NOW,
    policy={"stuck_ttl_seconds": 7200, "max_future_skew_seconds": 300},
)
check("new interaction does not mutate validated Stuck", validated_stuck == original)
check("new interaction begins queued", state["phase"] == "queued")
check("new interaction records one reservation", len(state["message_reservations"]) == 1)

attached = reducer._attach_resolved_task(state, resolved, now_epoch=NOW)
check("resolved task attachment enters preparing", attached["phase"] == "preparing")
check("resolved task attachment stores fingerprint", attached["task_fingerprint"] == reducer.task_fingerprint(resolved))
check("attachment does not mutate prior state", state["resolved_task"] is None)

replayed = reducer._ingest_stuck(
    state,
    validated_stuck,
    received_at_epoch=NOW,
    policy={"stuck_ttl_seconds": 7200, "max_future_skew_seconds": 300},
)
check("exact Stuck replay returns equal aggregate", replayed == state)

try:
    reducer.resolve_task({**stuck, "task_ref": None, "task_description": None})
except contracts.TaskInitiationContractError as exc:
    check("reducer raises contract-owned error type", exc.code == "task_unresolved")
else:
    check("reducer raises contract-owned error type", False)

support.finish("reducer_smoke")

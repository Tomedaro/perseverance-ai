#!/usr/bin/env python3
"""Read-only baseline reporter smoke tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
import uuid

from ai_system.task_initiation_baseline import collect_baseline
from ai_system.task_initiation_kernel import TaskInitiationKernel
from ai_system.task_initiation_store import default_state_dir
from ai_system.io_utils import atomic_write_json

import task_initiation_test_support as support

check = support.check


check(
    "default state dir resolves",
    isinstance(default_state_dir(), Path)
    and default_state_dir().is_absolute()
    and default_state_dir().name == "task-initiation",
)



class Clock:
    def __init__(self, now: int) -> None:
        self.now = now

    def __call__(self) -> int:
        return self.now


base = 1_800_000_000
clock = Clock(base)
state_dir = Path(tempfile.mkdtemp(prefix="ti_baseline_"))
kernel = TaskInitiationKernel(state_dir, clock=clock, busy_timeout_seconds=0.2)
kernel.initialize()

event_id = str(uuid.uuid4())
stuck = {
    "schema_version": "task_initiation_stuck.v1",
    "event_id": event_id,
    "source": "tasker",
    "occurred_at_epoch": base - 10,
    "task_ref": None,
    "task_description": "Baseline private task label",
}
operation = kernel.ingest_stuck(stuck)
card = operation.result["card"]

receipt_dir = Path(tempfile.mkdtemp(prefix="ti_receipts_"))
receipt_id = str(uuid.uuid4())
posted = card["issued_at_epoch"] + 2
receipt = {
    "schema_version": "task_initiation_card_receipt.v1",
    "receipt_id": receipt_id,
    "card_id": card["card_id"],
    "posted_at_epoch": posted,
}
atomic_write_json(
    receipt_dir / f"{receipt_id}.json",
    {
        "schema_version": "task_initiation_transport_event.v1",
        "kind": "card_receipt",
        "receipt": receipt,
        "kernel_persisted": False,
    },
)

clock.now = card["issued_at_epoch"] + 5
response = {
    "schema_version": "task_initiation_response.v1",
    "response_id": str(uuid.uuid4()),
    "card_id": card["card_id"],
    "action": "start",
    "detail": None,
    "occurred_at_epoch": card["issued_at_epoch"] + 4,
}
kernel.respond(response)

db_path = state_dir / "kernel.sqlite3"
def db_sha256() -> str:
    return hashlib.sha256(db_path.read_bytes()).hexdigest()

before_report_hash = db_sha256()
report = collect_baseline(
    state_dir=state_dir,
    receipt_events_dir=receipt_dir,
    generated_at_epoch=base + 100,
)
after_report_hash = db_sha256()
check("report kind", report["report_kind"] == "task_initiation_baseline")
check("does not freeze Outcome", report["outcome_schema_frozen"] is False)
check("one interaction", report["summary"]["interactions"] == 1)
check("one Card", report["summary"]["cards"] == 1)
check("one Receipt", report["summary"]["cards_with_receipt"] == 1)
check("one Response", report["summary"]["cards_with_response"] == 1)
check("Start counted", report["summary"]["action_counts"] == {"start": 1})
check("report is read only", before_report_hash == after_report_hash)
check("trigger to issue cross-clock diagnostic", report["summary"]["median_trigger_to_card_issue_seconds"] == 10)
check("server receipt to issue", report["summary"]["median_request_received_to_card_issue_seconds"] == 0)
check("trigger to post", report["summary"]["median_trigger_to_card_post_seconds"] == 12)
check("post to response", report["summary"]["median_card_post_to_response_seconds"] == 2)
check("post to Start", report["summary"]["median_card_post_to_start_seconds"] == 2)
check("trigger to Start", report["summary"]["median_trigger_to_start_seconds"] == 14)
interaction = report["interactions"][0]
check("labels redacted by default", "task_label" not in interaction)
check("fingerprint retained", isinstance(interaction["task_fingerprint"], str))
check("revision action", interaction["revisions"][0]["response_action"] == "start")
check("revision server issue latency", interaction["revisions"][0]["request_received_to_card_issue_seconds"] == 0)
check("revision post to Start", interaction["revisions"][0]["card_post_to_start_seconds"] == 2)
check("receipt id linked", interaction["revisions"][0]["receipt_id"] == receipt_id)

with_labels = collect_baseline(
    state_dir=state_dir,
    receipt_events_dir=receipt_dir,
    include_task_labels=True,
    generated_at_epoch=base + 101,
)
check("labels opt-in", with_labels["interactions"][0]["task_label"] == "Baseline private task label")

# A second immutable wrapper for the same Card does not become authority.  The
# reporter chooses earliest posting evidence and surfaces multiplicity.
receipt2_id = str(uuid.uuid4())
atomic_write_json(
    receipt_dir / f"{receipt2_id}.json",
    {
        "schema_version": "task_initiation_transport_event.v1",
        "kind": "card_receipt",
        "receipt": {
            **receipt,
            "receipt_id": receipt2_id,
            "posted_at_epoch": posted + 1,
        },
        "kernel_persisted": False,
    },
)
ambiguous = collect_baseline(
    state_dir=state_dir,
    receipt_events_dir=receipt_dir,
    generated_at_epoch=base + 102,
)
check(
    "multiple receipt diagnostic",
    f"multiple_receipts_for_card:{card['card_id']}:2" in ambiguous["diagnostics"],
)
check(
    "earliest receipt remains metric source",
    ambiguous["interactions"][0]["revisions"][0]["card_posted_at_epoch"] == posted,
)

print(json.dumps(report["summary"], sort_keys=True))
support.finish("task_initiation_baseline_smoke")

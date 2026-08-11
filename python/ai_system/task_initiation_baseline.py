"""Read-only baseline metrics for the task-initiation loop.

This module deliberately does not define ``task_initiation_outcome.v1``.  It
only derives pre-Milestone-5 mechanical timing/action evidence from the
validated kernel aggregate plus optional immutable Tasker Card Receipt events.

The report is diagnostic/evaluation data, not lifecycle authority.  It never
mutates the kernel database or synchronized vault.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
from statistics import median
import time
from typing import Any, Iterable, Mapping

from ai_system import task_initiation_codec as codec
from ai_system import task_initiation_contracts as contracts
from ai_system.task_initiation_kernel import TaskInitiationKernel
from ai_system.task_initiation_store import TaskInitiationStore, default_state_dir


def _positive_epoch(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def _delta(later: Any, earlier: Any) -> int | None:
    left = _positive_epoch(later)
    right = _positive_epoch(earlier)
    if left is None or right is None or left < right:
        return None
    return left - right


def _median(values: Iterable[int | None]) -> float | int | None:
    clean = [value for value in values if isinstance(value, int) and value >= 0]
    if not clean:
        return None
    result = median(clean)
    return int(result) if float(result).is_integer() else float(result)


def _load_receipt_events(receipt_events_dir: Path | None) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """Return validated Receipt evidence grouped by Card ID plus diagnostics.

    The synchronized wrapper is intentionally not a public lifecycle contract;
    only the nested frozen Card Receipt is validated as boundary evidence.
    Malformed files are ignored and surfaced as report diagnostics.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    diagnostics: list[str] = []
    if receipt_events_dir is None:
        return grouped, diagnostics
    if not receipt_events_dir.is_absolute():
        raise ValueError("receipt_events_dir must be absolute")
    if not receipt_events_dir.exists():
        diagnostics.append("receipt_events_dir_missing")
        return grouped, diagnostics
    if not receipt_events_dir.is_dir():
        diagnostics.append("receipt_events_path_not_directory")
        return grouped, diagnostics

    for path in sorted(receipt_events_dir.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            diagnostics.append(f"ignored_non_regular_receipt_event:{path.name}")
            continue
        try:
            value = codec.strict_json_loads(path.read_text(encoding="utf-8"))
            if not isinstance(value, Mapping):
                raise ValueError("wrapper is not an object")
            if value.get("schema_version") != "task_initiation_transport_event.v1":
                raise ValueError("unexpected wrapper schema")
            if value.get("kind") != "card_receipt":
                raise ValueError("unexpected wrapper kind")
            receipt = contracts.validate_card_receipt(value.get("receipt", {}))
            if path.name != f"{receipt['receipt_id']}.json":
                raise ValueError("receipt filename/id mismatch")
        except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError, contracts.TaskInitiationContractError) as exc:
            diagnostics.append(f"invalid_receipt_event:{path.name}:{type(exc).__name__}")
            continue
        grouped.setdefault(receipt["card_id"], []).append(receipt)

    for receipts in grouped.values():
        receipts.sort(key=lambda item: (item["posted_at_epoch"], item["receipt_id"]))
    return grouped, diagnostics


def _event_ids(store: TaskInitiationStore) -> list[str]:
    with store.read_connection() as conn:
        rows = conn.execute("SELECT event_id FROM interactions ORDER BY created_at_epoch, event_id").fetchall()
        return [str(row["event_id"]) for row in rows]


def _task_label(aggregate: Mapping[str, Any]) -> str | None:
    resolved = aggregate.get("resolved_task")
    if not isinstance(resolved, Mapping):
        return None
    value = resolved.get("label")
    return value if isinstance(value, str) and value else None


def collect_baseline(
    *,
    state_dir: Path,
    receipt_events_dir: Path | None = None,
    include_task_labels: bool = False,
    busy_timeout_seconds: float = 5.0,
    generated_at_epoch: int | None = None,
) -> dict[str, Any]:
    """Collect read-only mechanical baseline evidence.

    ``state_dir`` must point at the already initialized private kernel state.
    The function validates the database through the existing store/kernel
    authorities and never calls ``initialize()``.
    """
    if not state_dir.is_absolute():
        raise ValueError("state_dir must be absolute")
    if generated_at_epoch is None:
        generated_at_epoch = int(time.time())
    if isinstance(generated_at_epoch, bool) or not isinstance(generated_at_epoch, int) or generated_at_epoch <= 0:
        raise ValueError("generated_at_epoch must be a positive integer")

    store = TaskInitiationStore(state_dir, busy_timeout_seconds=busy_timeout_seconds)
    store.check_database()
    kernel = TaskInitiationKernel(state_dir, busy_timeout_seconds=busy_timeout_seconds)
    receipts_by_card, diagnostics = _load_receipt_events(receipt_events_dir)

    interactions: list[dict[str, Any]] = []
    action_counts: Counter[str] = Counter()
    lifecycle_status_counts: Counter[str] = Counter()
    trigger_to_issue: list[int | None] = []
    received_to_issue: list[int | None] = []
    trigger_to_post: list[int | None] = []
    post_to_response: list[int | None] = []
    post_to_start: list[int | None] = []
    trigger_to_start: list[int | None] = []
    total_revisions = 0
    cards_with_receipt = 0
    cards_with_response = 0

    for event_id in _event_ids(store):
        shown = kernel.show(event_id, include_sensitive=True)
        aggregate = shown["aggregate"]
        revisions_out: list[dict[str, Any]] = []
        request_occurred = aggregate.get("request_occurred_at_epoch")
        request_received = aggregate.get("request_received_at_epoch")

        for revision in aggregate.get("revisions", []):
            total_revisions += 1
            card_id = revision["card_id"]
            receipt_candidates = receipts_by_card.get(card_id, [])
            receipt = receipt_candidates[0] if receipt_candidates else None
            receipt_posted = receipt["posted_at_epoch"] if receipt else None
            if receipt is not None:
                cards_with_receipt += 1
            if len(receipt_candidates) > 1:
                diagnostics.append(f"multiple_receipts_for_card:{card_id}:{len(receipt_candidates)}")

            response = revision.get("response")
            response_action = response.get("action") if isinstance(response, Mapping) else None
            response_occurred = response.get("occurred_at_epoch") if isinstance(response, Mapping) else None
            response_received = response.get("received_at_epoch") if isinstance(response, Mapping) else None
            response_usable = bool(response.get("occurred_at_epoch_usable")) if isinstance(response, Mapping) else False
            if isinstance(response_action, str):
                action_counts[response_action] += 1
                cards_with_response += 1

            card_issued = revision.get("card_issued_at_epoch")
            trigger_issue = _delta(card_issued, request_occurred)
            server_issue = _delta(card_issued, request_received)
            trigger_post = _delta(receipt_posted, request_occurred)
            post_response = _delta(response_occurred, receipt_posted) if response_usable else None
            post_start = post_response if response_action == "start" else None
            trigger_to_issue.append(trigger_issue)
            received_to_issue.append(server_issue)
            trigger_to_post.append(trigger_post)
            post_to_response.append(post_response)
            post_to_start.append(post_start)

            revision_record: dict[str, Any] = {
                "revision": revision["revision"],
                "card_id": card_id,
                "card_issued_at_epoch": card_issued,
                "card_expires_at_epoch": revision.get("card_expires_at_epoch"),
                "card_posted_at_epoch": receipt_posted,
                "receipt_id": receipt.get("receipt_id") if receipt else None,
                "response_action": response_action,
                "response_occurred_at_epoch": response_occurred,
                "response_received_at_epoch": response_received,
                "response_occurred_at_epoch_usable": response_usable if response is not None else None,
                "trigger_to_card_issue_seconds": trigger_issue,
                "request_received_to_card_issue_seconds": server_issue,
                "trigger_to_card_post_seconds": trigger_post,
                "card_post_to_response_seconds": post_response,
                "card_post_to_start_seconds": post_start,
                "evidence_issues": sorted(revision.get("evidence_issues", [])),
            }
            revisions_out.append(revision_record)

        status = aggregate.get("terminal_status") or "active"
        lifecycle_status_counts[str(status)] += 1
        start_delta = _delta(aggregate.get("start_at_epoch"), request_occurred)
        trigger_to_start.append(start_delta)
        item: dict[str, Any] = {
            "event_id": event_id,
            "interaction_id": aggregate.get("interaction_id"),
            "task_fingerprint": aggregate.get("task_fingerprint"),
            "phase": aggregate.get("phase"),
            "terminal_status": aggregate.get("terminal_status"),
            "resolution_reason": aggregate.get("resolution_reason"),
            "request_occurred_at_epoch": request_occurred,
            "request_received_at_epoch": request_received,
            "request_transport_seconds": _delta(request_received, request_occurred),
            "revision_count": len(revisions_out),
            "first_response_at_epoch": aggregate.get("first_response_at_epoch"),
            "first_response_received_at_epoch": aggregate.get("first_response_received_at_epoch"),
            "start_at_epoch": aggregate.get("start_at_epoch"),
            "start_received_at_epoch": aggregate.get("start_received_at_epoch"),
            "trigger_to_start_seconds": start_delta,
            "terminal_at_epoch": aggregate.get("terminal_at_epoch"),
            "evidence_issues": sorted(aggregate.get("evidence_issues", [])),
            "revisions": revisions_out,
        }
        if include_task_labels:
            item["task_label"] = _task_label(aggregate)
        interactions.append(item)

    return {
        "report_kind": "task_initiation_baseline",
        "generated_at_epoch": generated_at_epoch,
        "outcome_schema_frozen": False,
        "authority": "read_only_derived_evidence",
        "receipt_events_dir": str(receipt_events_dir) if receipt_events_dir is not None else None,
        "summary": {
            "interactions": len(interactions),
            "cards": total_revisions,
            "cards_with_receipt": cards_with_receipt,
            "cards_with_response": cards_with_response,
            "action_counts": dict(sorted(action_counts.items())),
            "lifecycle_status_counts": dict(sorted(lifecycle_status_counts.items())),
            "median_trigger_to_card_issue_seconds": _median(trigger_to_issue),
            "median_request_received_to_card_issue_seconds": _median(received_to_issue),
            "median_trigger_to_card_post_seconds": _median(trigger_to_post),
            "median_card_post_to_response_seconds": _median(post_to_response),
            "median_card_post_to_start_seconds": _median(post_to_start),
            "median_trigger_to_start_seconds": _median(trigger_to_start),
        },
        "diagnostics": sorted(set(diagnostics)),
        "interactions": interactions,
    }


def _default_receipt_events_dir() -> Path | None:
    raw = os.environ.get("AI_DIR", "")
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        return None
    return path / "events" / "task-initiation-transport" / "receipts"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Print read-only pre-Outcome task-initiation baseline evidence."
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=default_state_dir(),
        help="Initialized task-initiation kernel state directory.",
    )
    parser.add_argument(
        "--receipt-events-dir",
        type=Path,
        default=_default_receipt_events_dir(),
        help="Optional immutable Receipt evidence directory. Defaults from AI_DIR when set.",
    )
    parser.add_argument(
        "--include-task-labels",
        action="store_true",
        help="Include resolved task labels in local output (off by default).",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    report = collect_baseline(
        state_dir=args.state_dir.expanduser().resolve(),
        receipt_events_dir=(
            args.receipt_events_dir.expanduser().resolve()
            if args.receipt_events_dir is not None
            else None
        ),
        include_task_labels=args.include_task_labels,
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

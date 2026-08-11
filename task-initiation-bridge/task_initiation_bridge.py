#!/usr/bin/env python3
"""Syncthing/Obsidian transport adapter for the task-initiation kernel.

Phone/Tasker owns immutable Stuck, Response, and frozen Card Receipt v1 files in
vault inbox queues.  This bridge owns queue validation, kernel invocation,
immutable Card publication, and processed/failed archival.

The kernel database remains XDG-local and is never synchronized through the
Obsidian vault.  Card Receipt v1 is frozen as single-phone notification-post evidence but
remains deliberately transport-only and outside authoritative kernel state.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from ai_system import task_initiation_codec as codec
from ai_system import task_initiation_contracts as contracts
from ai_system.io_utils import append_jsonl, atomic_write_json
from ai_system.queue import list_stable_json_queue_files, move_unique
from ai_system.task_initiation_errors import (
    KernelBusyError,
    KernelCorruptionError,
    KernelNotFoundError,
    KernelRefusalError,
    KernelStorageError,
)
from ai_system.task_initiation_kernel import ResolutionInput, TaskInitiationKernel
from ai_system.time_utils import get_timezone


AI_DIR = Path(
    os.environ.get("AI_DIR", "/home/daniil/Sync/Perseverance.Gu/AI")
).expanduser()

_XDG_STATE_HOME = Path(
    os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))
).expanduser()
KERNEL_STATE_DIR = Path(
    os.environ.get(
        "TASK_INITIATION_STATE_DIR",
        str(_XDG_STATE_HOME / "perseverance-ai" / "task-initiation"),
    )
).expanduser()
BRIDGE_STATE_DIR = Path(
    os.environ.get(
        "TASK_INITIATION_BRIDGE_STATE_DIR",
        str(_XDG_STATE_HOME / "perseverance-ai" / "task-initiation-bridge"),
    )
).expanduser()

STABILITY_SECONDS = int(
    os.environ.get("TASK_INITIATION_BRIDGE_STABILITY_SECONDS", "2")
)
BUSY_TIMEOUT_SECONDS = float(
    os.environ.get("TASK_INITIATION_BRIDGE_BUSY_TIMEOUT_SECONDS", "5")
)
TIMEZONE = get_timezone(os.environ.get("TASK_INITIATION_BRIDGE_TIMEZONE"))

QUEUE_ROOT = AI_DIR / "inbox" / "task-initiation"
STUCK_INBOX = QUEUE_ROOT / "stuck"
RESPONSE_INBOX = QUEUE_ROOT / "responses"
RECEIPT_INBOX = QUEUE_ROOT / "receipts"
PROCESSED_ROOT = QUEUE_ROOT / "processed"
FAILED_ROOT = QUEUE_ROOT / "failed"

PHONE_ROOT = AI_DIR / "outbox" / "to-phone" / "task-initiation"
CARD_OUTBOX = PHONE_ROOT / "cards"
CLOSED_CARD_ARCHIVE = PHONE_ROOT / "cards-closed"

STATUS_JSON = BRIDGE_STATE_DIR / "status.json"
LOCAL_EVENTS_DIR = BRIDGE_STATE_DIR / "events"
RECEIPT_EVENTS_DIR = (
    AI_DIR / "events" / "task-initiation-transport" / "receipts"
)

LOCK_FILE = BRIDGE_STATE_DIR / "bridge.lock"
RECEIPT_RESERVATIONS = BRIDGE_STATE_DIR / "receipt-reservations"

_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_TASKER_LITERAL_RE = re.compile(r"%[A-Za-z0-9_]+")


@dataclass
class RunSummary:
    processed_stuck: int = 0
    processed_responses: int = 0
    processed_receipts: int = 0
    failed_files: int = 0
    deferred_files: int = 0
    reconciled_interactions: int = 0
    closed_cards: int = 0

    @property
    def processed_total(self) -> int:
        return (
            self.processed_stuck
            + self.processed_responses
            + self.processed_receipts
        )

    def to_dict(self) -> dict[str, int]:
        return {
            "processed_stuck": self.processed_stuck,
            "processed_responses": self.processed_responses,
            "processed_receipts": self.processed_receipts,
            "processed_total": self.processed_total,
            "failed_files": self.failed_files,
            "deferred_files": self.deferred_files,
            "reconciled_interactions": self.reconciled_interactions,
            "closed_cards": self.closed_cards,
        }


class PermanentQueueError(ValueError):
    """The queue item itself cannot succeed without being changed."""


class BackpressureQueueError(RuntimeError):
    """The valid item is waiting for the single phone Card slot."""


class OperationalQueueError(RuntimeError):
    """The queue item should stay in place for operator action or retry."""


class AlreadyRunning(RuntimeError):
    pass


def now_epoch() -> int:
    return int(time.time())


def today() -> str:
    return datetime.now(TIMEZONE).strftime("%Y-%m-%d")


def ensure_dirs() -> None:
    # Synced vault directories are ordinary user-visible transport state.
    for path in [
        STUCK_INBOX,
        RESPONSE_INBOX,
        RECEIPT_INBOX,
        PROCESSED_ROOT / "stuck",
        PROCESSED_ROOT / "responses",
        PROCESSED_ROOT / "receipts",
        FAILED_ROOT / "stuck",
        FAILED_ROOT / "responses",
        FAILED_ROOT / "receipts",
        CARD_OUTBOX,
        CLOSED_CARD_ARCHIVE,
        RECEIPT_EVENTS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)

    # Local bridge state can contain idempotency evidence.  Keep it private,
    # and let TaskInitiationKernel create/validate its own 0700 state root.
    # Pre-creating the kernel directory with the process umask would violate
    # the kernel's fail-closed permission contract.
    BRIDGE_STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(BRIDGE_STATE_DIR, 0o700)
    RECEIPT_RESERVATIONS.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(RECEIPT_RESERVATIONS, 0o700)
    LOCAL_EVENTS_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(LOCAL_EVENTS_DIR, 0o700)


def _acquire_lock() -> Any:
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    handle = LOCK_FILE.open("a+", encoding="utf-8")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        raise AlreadyRunning("task-initiation bridge already running") from exc
    return handle


def _strict_object(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise PermanentQueueError("symbolic links are not allowed")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise OperationalQueueError(f"cannot read queue file: {exc}") from exc

    try:
        value = codec.strict_json_loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        raise PermanentQueueError("invalid JSON") from exc

    if not isinstance(value, dict):
        raise PermanentQueueError("queue payload must be a JSON object")
    return value


def _validate_filename(path: Path, message_id: Any, field: str) -> str:
    if _TASKER_LITERAL_RE.search(path.name):
        raise PermanentQueueError("unexpanded Tasker variable in filename")
    if not isinstance(message_id, str) or not _UUID4_RE.fullmatch(message_id):
        raise PermanentQueueError(f"invalid {field}")
    if path.name != f"{message_id}.json":
        raise PermanentQueueError(
            f"filename must equal {field} with .json suffix"
        )
    return message_id


def transport_resolution() -> ResolutionInput:
    """Return the Tasker adapter's self-contained resolution input.

    The phone captures the task label in the immutable Stuck file at press
    time.  Re-resolving from the laptop's current session after an offline
    delay could silently bind the event to a different task.
    """
    return ResolutionInput(tasks={}, active_session=None)


def _canonical_equal(path: Path, value: Mapping[str, Any]) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        existing = codec.strict_json_loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        return False
    return (
        isinstance(existing, dict)
        and codec.canonical_json(existing) == codec.canonical_json(value)
    )


def _active_card_paths() -> list[Path]:
    if not CARD_OUTBOX.exists():
        return []
    return sorted(
        path
        for path in CARD_OUTBOX.iterdir()
        if path.suffix == ".json" and not path.name.startswith(".")
    )


def _validate_active_card_surface() -> list[Path]:
    occupied = _active_card_paths()
    malformed = [
        path.name
        for path in occupied
        if (
            path.is_symlink()
            or not path.is_file()
            or not _UUID4_RE.fullmatch(path.stem)
        )
    ]
    if malformed:
        raise OperationalQueueError(
            "unexpected file in phone Card outbox: " + ", ".join(malformed)
        )
    if len(occupied) > 1:
        raise OperationalQueueError(
            "multiple active phone Cards: "
            + ", ".join(path.name for path in occupied)
        )
    return occupied


def _ensure_phone_card_slot_available() -> None:
    occupied = _validate_active_card_surface()
    if not occupied:
        return
    raise BackpressureQueueError(
        "phone Card outbox occupied by " + occupied[0].name
    )


def _move_card_exact(source: Path, destination: Path, *, label: str) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        source_value = _strict_object(source)
        if not _canonical_equal(destination, source_value):
            raise OperationalQueueError(
                f"{label} Card conflict for {destination.name}"
            )
        source.unlink()
    else:
        source.replace(destination)
    return destination


def _retire_card(card_id: str) -> Path | None:
    """Move a no-longer-actionable Card out of the phone queue.

    A notification Receipt is only posting evidence and does not retire the
    Card.  Cards leave the active queue only after a Response or expiry.
    """
    active_path = CARD_OUTBOX / f"{card_id}.json"
    closed_path = CLOSED_CARD_ARCHIVE / f"{card_id}.json"
    if active_path.exists():
        return _move_card_exact(active_path, closed_path, label="closed")
    return closed_path if closed_path.exists() else None


def _close_expired_cards(at_epoch: int) -> int:
    closed = 0
    for path in _validate_active_card_surface():
        try:
            card = contracts.validate_card(_strict_object(path))
            _validate_filename(path, card.get("card_id"), "card_id")
        except (PermanentQueueError, contracts.TaskInitiationContractError) as exc:
            raise OperationalQueueError(
                f"invalid active Card {path.name}: {exc}"
            ) from exc

        closed_path = CLOSED_CARD_ARCHIVE / path.name
        if closed_path.exists():
            if not _canonical_equal(closed_path, card):
                raise OperationalQueueError(
                    f"active/closed Card conflict for {path.name}"
                )
            # Syncthing may resurrect a deleted file when deletion races a
            # modification.  The immutable closed marker wins.
            path.unlink()
            closed += 1
            continue

        if card["expires_at_epoch"] > at_epoch:
            continue
        _retire_card(card["card_id"])
        closed += 1
    return closed


def publish_card(card: Mapping[str, Any]) -> Path:
    validated = contracts.validate_card(card)
    card_id = validated["card_id"]
    active_path = CARD_OUTBOX / f"{card_id}.json"
    closed_path = CLOSED_CARD_ARCHIVE / f"{card_id}.json"

    # Exact replay after a Response or expiry must never resurrect an old
    # notification.  The retired Card remains an immutable replay marker.
    if closed_path.exists():
        if not _canonical_equal(closed_path, validated):
            raise OperationalQueueError(
                f"closed Card conflict for card_id {card_id}"
            )
        if active_path.exists():
            if not _canonical_equal(active_path, validated):
                raise OperationalQueueError(
                    f"active/closed Card conflict for card_id {card_id}"
                )
            active_path.unlink()
        return closed_path

    if active_path.exists():
        if not _canonical_equal(active_path, validated):
            raise OperationalQueueError(
                f"active Card conflict for card_id {card_id}"
            )
        return active_path

    _ensure_phone_card_slot_available()
    atomic_write_json(active_path, validated)
    return active_path


def _processed_dir(kind: str) -> Path:
    return PROCESSED_ROOT / kind / today()


def _failed_dir(kind: str) -> Path:
    return FAILED_ROOT / kind / today()


def _archive_processed(path: Path, kind: str) -> Path:
    return move_unique(path, _processed_dir(kind))


def _archive_failed(path: Path, kind: str, error: Exception) -> Path:
    moved = move_unique(path, _failed_dir(kind))
    atomic_write_json(
        moved.with_name(moved.name + ".error.json"),
        {
            "source_file": moved.name,
            "queue_kind": kind,
            "error_type": type(error).__name__,
            "error": str(error),
            "failed_at_epoch": now_epoch(),
        },
    )
    return moved


def _append_transport_event(event: Mapping[str, Any]) -> None:
    payload = {
        "schema_version": "task_initiation_transport_event.v1",
        "recorded_at_epoch": now_epoch(),
        **dict(event),
    }
    # Mutable append-only diagnostics stay local.  Writing a daily JSONL
    # heartbeat inside Syncthing would create avoidable churn and conflict
    # opportunities; only immutable Receipt evidence is synchronized.
    append_jsonl(LOCAL_EVENTS_DIR / f"{today()}.jsonl", payload)


def _receipt_reservation_path(receipt_id: str) -> Path:
    return RECEIPT_RESERVATIONS / f"{receipt_id}.json"


def _receipt_event_value(receipt: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "task_initiation_transport_event.v1",
        "kind": "card_receipt",
        "receipt": dict(receipt),
        "kernel_persisted": False,
    }


def _receipt_event_path(receipt_id: str) -> Path:
    return RECEIPT_EVENTS_DIR / f"{receipt_id}.json"


def _receipt_event_matches(path: Path, expected: Mapping[str, Any]) -> bool:
    try:
        existing = _strict_object(path)
    except PermanentQueueError as exc:
        raise OperationalQueueError(
            f"invalid existing Receipt event {path.name}: {exc}"
        ) from exc
    return codec.canonical_json(existing) == codec.canonical_json(expected)


def _write_receipt_event(receipt: Mapping[str, Any]) -> Path:
    receipt_id = str(receipt["receipt_id"])
    path = _receipt_event_path(receipt_id)
    event = _receipt_event_value(receipt)
    if path.exists():
        if not _receipt_event_matches(path, event):
            raise PermanentQueueError(
                f"idempotency conflict for receipt_id {receipt_id}"
            )
        return path
    atomic_write_json(path, event)
    return path


def _record_receipt(receipt: Mapping[str, Any]) -> bool:
    validated = contracts.validate_card_receipt(receipt)
    receipt_id = validated["receipt_id"]
    reservation = _receipt_reservation_path(receipt_id)
    event_path = _receipt_event_path(receipt_id)
    expected_event = _receipt_event_value(validated)
    event_exists = event_path.exists()

    if event_exists and not _receipt_event_matches(event_path, expected_event):
        raise PermanentQueueError(
            f"idempotency conflict for receipt_id {receipt_id}"
        )

    reservation_exists = reservation.exists()
    if reservation_exists and not _canonical_equal(reservation, validated):
        raise PermanentQueueError(
            f"idempotency conflict for receipt_id {receipt_id}"
        )

    replay = reservation_exists or event_exists
    if not replay:
        card_id = validated["card_id"]
        active_card = CARD_OUTBOX / f"{card_id}.json"
        closed_card = CLOSED_CARD_ARCHIVE / f"{card_id}.json"
        if not active_card.exists() and not closed_card.exists():
            raise PermanentQueueError(
                f"receipt references unknown card_id {card_id}"
            )

    if not reservation_exists:
        atomic_write_json(reservation, validated)

    # Receipt reservation and evidence are independently idempotent.  A
    # Receipt proves posting only; it must not remove the still-actionable Card
    # or free the one-notification slot.
    _write_receipt_event(validated)
    return replay


def _translate_kernel_error(exc: Exception) -> Exception:
    if isinstance(
        exc,
        (
            contracts.TaskInitiationContractError,
            KernelRefusalError,
            KernelNotFoundError,
        ),
    ):
        return PermanentQueueError(str(exc))
    if isinstance(
        exc,
        (KernelBusyError, KernelCorruptionError, KernelStorageError),
    ):
        return OperationalQueueError(f"{type(exc).__name__}: {exc}")
    return exc


def _process_stuck(path: Path, kernel: TaskInitiationKernel) -> None:
    payload = _strict_object(path)
    event_id = _validate_filename(path, payload.get("event_id"), "event_id")
    if payload.get("task_ref") is not None:
        raise PermanentQueueError(
            "task_ref is not supported by the Tasker transport adapter"
        )
    description = payload.get("task_description")
    if not isinstance(description, str) or not description.strip():
        raise PermanentQueueError(
            "task_description is required by the offline-safe Tasker transport"
        )
    try:
        _ensure_phone_card_slot_available()
    except BackpressureQueueError:
        # Let a known event reach the kernel's exact-replay path.  A genuinely
        # new Stuck waits without creating an unpublished interaction.
        try:
            kernel.show(event_id)
        except KernelNotFoundError as exc:
            raise BackpressureQueueError(str(exc)) from exc
    try:
        operation = kernel.ingest_stuck(payload, resolution=transport_resolution())
        publish_card(operation.result["card"])
    except Exception as exc:
        translated = _translate_kernel_error(exc)
        if translated is exc:
            raise
        raise translated from exc


def _process_response(path: Path, kernel: TaskInitiationKernel) -> None:
    payload = _strict_object(path)
    _validate_filename(path, payload.get("response_id"), "response_id")
    try:
        operation = kernel.respond(payload, resolution=transport_resolution())
        # A valid Response proves that the phone saw this Card even if the
        # Card Receipt has not synchronized yet.  Free the one-Card
        # transport slot before publishing a follow-up revision.
        _retire_card(payload["card_id"])
        next_card = operation.result.get("next_card")
        if next_card is not None:
            publish_card(next_card)
    except Exception as exc:
        translated = _translate_kernel_error(exc)
        if translated is exc:
            raise
        raise translated from exc


def _process_receipt(path: Path, _kernel: TaskInitiationKernel) -> None:
    payload = _strict_object(path)
    _validate_filename(path, payload.get("receipt_id"), "receipt_id")
    try:
        _record_receipt(payload)
    except contracts.TaskInitiationContractError as exc:
        raise PermanentQueueError(str(exc)) from exc


def _queue_order_key(path: Path, timestamp_field: str) -> tuple[int, int, str]:
    try:
        payload = _strict_object(path)
        timestamp = payload.get(timestamp_field)
    except (PermanentQueueError, OperationalQueueError):
        timestamp = None
    if isinstance(timestamp, bool) or not isinstance(timestamp, int):
        timestamp = sys.maxsize
    try:
        modified_ns = path.stat().st_mtime_ns
    except OSError:
        modified_ns = sys.maxsize
    return timestamp, modified_ns, path.name


def _process_queue(
    *,
    kind: str,
    inbox: Path,
    timestamp_field: str,
    kernel: TaskInitiationKernel,
    handler: Callable[[Path, TaskInitiationKernel], None],
    summary: RunSummary,
) -> bool:
    operational_failure = False
    ready, _unstable, _ignored = list_stable_json_queue_files(
        inbox, STABILITY_SECONDS
    )

    ready.sort(key=lambda path: _queue_order_key(path, timestamp_field))

    for path in ready:
        try:
            handler(path, kernel)
        except PermanentQueueError as exc:
            _archive_failed(path, kind, exc)
            summary.failed_files += 1
            continue
        except BackpressureQueueError:
            summary.deferred_files += 1
            continue
        except OperationalQueueError as exc:
            summary.deferred_files += 1
            operational_failure = True
            _append_transport_event(
                {
                    "kind": "operational_failure",
                    "queue_kind": kind,
                    "source_file": path.name,
                    "error": str(exc),
                }
            )
            continue
        except Exception as exc:
            summary.deferred_files += 1
            operational_failure = True
            _append_transport_event(
                {
                    "kind": "unexpected_failure",
                    "queue_kind": kind,
                    "source_file": path.name,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
            continue

        _archive_processed(path, kind)
        if kind == "stuck":
            summary.processed_stuck += 1
        elif kind == "responses":
            summary.processed_responses += 1
        elif kind == "receipts":
            summary.processed_receipts += 1

    return operational_failure


def process_once() -> tuple[RunSummary, bool]:
    ensure_dirs()
    lock = _acquire_lock()
    try:
        kernel = TaskInitiationKernel(
            KERNEL_STATE_DIR,
            busy_timeout_seconds=BUSY_TIMEOUT_SECONDS,
        )
        kernel.initialize()
        summary = RunSummary()
        operational_failure = False

        reconciliation = kernel.reconcile()
        summary.reconciled_interactions = reconciliation["reconciled"]
        summary.closed_cards = _close_expired_cards(now_epoch())

        # Posting evidence is processed independently from lifecycle closure.
        # Responses may retire the active Card; the timer retries any Stuck
        # file deferred by the one-Card surface.
        operational_failure |= _process_queue(
            kind="receipts",
            inbox=RECEIPT_INBOX,
            timestamp_field="posted_at_epoch",
            kernel=kernel,
            handler=_process_receipt,
            summary=summary,
        )
        operational_failure |= _process_queue(
            kind="responses",
            inbox=RESPONSE_INBOX,
            timestamp_field="occurred_at_epoch",
            kernel=kernel,
            handler=_process_response,
            summary=summary,
        )
        operational_failure |= _process_queue(
            kind="stuck",
            inbox=STUCK_INBOX,
            timestamp_field="occurred_at_epoch",
            kernel=kernel,
            handler=_process_stuck,
            summary=summary,
        )

        atomic_write_json(
            STATUS_JSON,
            {
                "schema_version": "task_initiation_bridge_status.v1",
                "ran_at_epoch": now_epoch(),
                "ok": not operational_failure,
                **summary.to_dict(),
            },
        )
        return summary, operational_failure
    finally:
        lock.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Process one task-initiation Syncthing queue batch."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Compatibility flag; the bridge is always a one-shot processor.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    try:
        summary, operational_failure = process_once()
    except AlreadyRunning as exc:
        print(str(exc))
        return 0
    except Exception as exc:
        print(f"task-initiation bridge failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary.to_dict(), sort_keys=True))
    return 1 if operational_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())

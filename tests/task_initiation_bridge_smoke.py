#!/usr/bin/env python3

import importlib.util
import json
import os
import tempfile
import time
import uuid
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
BRIDGE_PATH = (
    REPO_ROOT
    / "modules/programs/ai/task-initiation-bridge/task_initiation_bridge.py"
)
BRIDGE_NIX = REPO_ROOT / "modules/programs/ai/task-initiation-bridge/default.nix"
MAIN_NIX = REPO_ROOT / "modules/programs/ai/default.nix"
VAULT_NIX = REPO_ROOT / "modules/programs/ai/vault-bridge/default.nix"
PYTHON_LIB = REPO_ROOT / "modules/programs/ai/python"


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def uid() -> str:
    return str(uuid.uuid4())


def load_bridge(ai_dir: Path, local_state: Path):
    os.environ["AI_DIR"] = str(ai_dir)
    os.environ["TASK_INITIATION_STATE_DIR"] = str(local_state / "kernel")
    os.environ["TASK_INITIATION_BRIDGE_STATE_DIR"] = str(
        local_state / "bridge"
    )
    os.environ["TASK_INITIATION_BRIDGE_STABILITY_SECONDS"] = "0"
    os.environ["TASK_INITIATION_BRIDGE_BUSY_TIMEOUT_SECONDS"] = "0"
    os.environ["TASK_INITIATION_BRIDGE_TIMEZONE"] = "Europe/Paris"
    os.environ["AI_TIMEZONE"] = "Europe/Paris"

    if str(PYTHON_LIB) not in os.sys.path:
        os.sys.path.insert(0, str(PYTHON_LIB))

    name = f"task_initiation_bridge_under_test_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, BRIDGE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    os.sys.modules[name] = module
    spec.loader.exec_module(module)
    module.ensure_dirs()
    return module


def write_active_session(ai_dir: Path, task: str) -> None:
    write_json(
        ai_dir / "state/session/current.json",
        {
            "session_id": "session-later-state",
            "status": "active",
            "task": task,
        },
    )


def stuck_payload(
    event_id: str,
    description: str | None = "Write the report",
    occurred_at: int | None = None,
) -> dict:
    return {
        "schema_version": "task_initiation_stuck.v1",
        "event_id": event_id,
        "source": "tasker",
        "occurred_at_epoch": occurred_at or int(time.time()),
        "task_ref": None,
        "task_description": description,
    }


def response_payload(
    card: dict,
    action: str,
    detail=None,
    response_id=None,
    occurred_at=None,
) -> dict:
    return {
        "schema_version": "task_initiation_response.v1",
        "response_id": response_id or uid(),
        "card_id": card["card_id"],
        "action": action,
        "detail": detail,
        "occurred_at_epoch": occurred_at or int(time.time()),
    }


def receipt_payload(card: dict, receipt_id=None) -> dict:
    return {
        "schema_version": "task_initiation_card_receipt.v1",
        "receipt_id": receipt_id or uid(),
        "card_id": card["card_id"],
        "posted_at_epoch": int(time.time()),
    }


def files(root: Path, pattern: str = "*.json") -> list[Path]:
    return sorted(root.rglob(pattern)) if root.exists() else []


def publish_stuck(module, *, description="Write the report") -> tuple[str, dict]:
    event_id = uid()
    write_json(
        module.STUCK_INBOX / f"{event_id}.json",
        stuck_payload(event_id, description),
    )
    summary, failed = module.process_once()
    assert summary.processed_stuck == 1 and not failed
    card_paths = files(module.CARD_OUTBOX)
    assert len(card_paths) == 1
    return event_id, read_json(card_paths[0])


def test_self_contained_stuck_publishes_one_card() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-stuck-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        event_id, card = publish_stuck(module)

        assert card["task_label"] == "Write the report"
        assert files(module.PROCESSED_ROOT / "stuck")
        assert module.STATUS_JSON.exists()
        assert module.STATUS_JSON.parent == root / "local/bridge"
        assert (root / "local/kernel/kernel.sqlite3").exists()
        assert not (module.STUCK_INBOX / f"{event_id}.json").exists()


def test_captured_description_wins_over_later_laptop_session() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-captured-") as tmp:
        root = Path(tmp)
        ai_dir = root / "AI"
        module = load_bridge(ai_dir, root / "local")
        write_active_session(ai_dir, "A different task after reconnect")

        _, card = publish_stuck(module, description="Task seen on the phone")

        assert card["task_label"] == "Task seen on the phone"


def test_stuck_publish_failure_retries_exact_kernel_result() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-stuck-repair-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        event_id = uid()
        payload = stuck_payload(event_id)
        source = module.STUCK_INBOX / f"{event_id}.json"
        write_json(source, payload)

        original_publish = module.publish_card
        module.publish_card = lambda _card: (_ for _ in ()).throw(
            module.OperationalQueueError("injected publish failure")
        )
        first, failed = module.process_once()

        assert failed and first.deferred_files == 1
        assert source.exists() and not files(module.CARD_OUTBOX)
        assert files(module.LOCAL_EVENTS_DIR, "*.jsonl")
        synced_event_root = module.RECEIPT_EVENTS_DIR.parent
        assert not list(synced_event_root.glob("*.jsonl"))
        kernel = module.TaskInitiationKernel(module.KERNEL_STATE_DIR)
        assert len(kernel.list_active()) == 1

        module.publish_card = original_publish
        repaired, failed = module.process_once()

        assert repaired.processed_stuck == 1 and not failed
        assert not source.exists() and len(files(module.CARD_OUTBOX)) == 1
        with module.TaskInitiationKernel(
            module.KERNEL_STATE_DIR
        )._store.read_connection() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE kind='stuck'"
            ).fetchone()[0]
        assert count == 1


def test_exact_stuck_replay_does_not_duplicate_active_card() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-replay-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        event_id = uid()
        payload = stuck_payload(event_id)
        source = module.STUCK_INBOX / f"{event_id}.json"
        write_json(source, payload)
        first, failed = module.process_once()
        assert first.processed_stuck == 1 and not failed
        first_card = read_json(files(module.CARD_OUTBOX)[0])

        write_json(source, payload)
        replay, failed = module.process_once()

        assert replay.processed_stuck == 1 and not failed
        assert len(files(module.CARD_OUTBOX)) == 1
        assert read_json(files(module.CARD_OUTBOX)[0]) == first_card


def test_receipt_records_evidence_but_keeps_card_actionable() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-receipt-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)

        receipt = receipt_payload(card)
        receipt_path = module.RECEIPT_INBOX / f"{receipt['receipt_id']}.json"
        write_json(receipt_path, receipt)
        summary, failed = module.process_once()

        assert summary.processed_receipts == 1 and not failed
        active_path = module.CARD_OUTBOX / f"{card['card_id']}.json"
        assert active_path.exists()
        assert not (module.CLOSED_CARD_ARCHIVE / active_path.name).exists()
        event_path = module.RECEIPT_EVENTS_DIR / f"{receipt['receipt_id']}.json"
        event = read_json(event_path)
        assert event["kind"] == "card_receipt"
        assert event["kernel_persisted"] is False
        assert event["receipt"] == receipt

        # Posting evidence must not free the one-notification slot.
        second_id = uid()
        write_json(
            module.STUCK_INBOX / f"{second_id}.json",
            stuck_payload(second_id, "Second task"),
        )
        deferred, failed = module.process_once()
        assert deferred.processed_stuck == 0 and deferred.deferred_files == 1
        assert not failed
        assert active_path.exists()


def test_multiple_posting_receipts_for_one_card_are_independent() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-multi-receipt-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)

        first = receipt_payload(card)
        second = receipt_payload(card)
        second["posted_at_epoch"] = first["posted_at_epoch"] + 1
        write_json(
            module.RECEIPT_INBOX / f"{first['receipt_id']}.json", first
        )
        write_json(
            module.RECEIPT_INBOX / f"{second['receipt_id']}.json", second
        )

        summary, failed = module.process_once()

        assert summary.processed_receipts == 2 and not failed
        assert (module.CARD_OUTBOX / f"{card['card_id']}.json").exists()
        assert read_json(
            module.RECEIPT_EVENTS_DIR / f"{first['receipt_id']}.json"
        )["receipt"] == first
        assert read_json(
            module.RECEIPT_EVENTS_DIR / f"{second['receipt_id']}.json"
        )["receipt"] == second


def test_response_retire_failure_retries_exact_kernel_result() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-response-repair-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)
        response = response_payload(card, "start")
        source = module.RESPONSE_INBOX / f"{response['response_id']}.json"
        write_json(source, response)

        original_retire = module._retire_card
        module._retire_card = lambda _card_id: (_ for _ in ()).throw(
            module.OperationalQueueError("injected retire failure")
        )
        first, failed = module.process_once()

        assert failed and first.deferred_files == 1
        assert source.exists()
        assert (module.CARD_OUTBOX / f"{card['card_id']}.json").exists()

        module._retire_card = original_retire
        repaired, failed = module.process_once()

        assert repaired.processed_responses == 1 and not failed
        assert not source.exists() and not files(module.CARD_OUTBOX)
        assert (
            module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json"
        ).exists()
        with module.TaskInitiationKernel(
            module.KERNEL_STATE_DIR
        )._store.read_connection() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE kind='response'"
            ).fetchone()[0]
        assert count == 1


def test_shrink_publish_failure_repairs_followup_card() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-shrink-repair-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)
        response = response_payload(card, "shrink", "Still too large")
        source = module.RESPONSE_INBOX / f"{response['response_id']}.json"
        write_json(source, response)

        original_publish = module.publish_card

        def fail_revision_two(value):
            if value.get("revision") == 2:
                raise module.OperationalQueueError("injected follow-up failure")
            return original_publish(value)

        module.publish_card = fail_revision_two
        first, failed = module.process_once()

        assert failed and first.deferred_files == 1
        assert source.exists() and not files(module.CARD_OUTBOX)
        assert files(module.LOCAL_EVENTS_DIR, "*.jsonl")
        synced_event_root = module.RECEIPT_EVENTS_DIR.parent
        assert not list(synced_event_root.glob("*.jsonl"))
        assert (
            module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json"
        ).exists()

        module.publish_card = original_publish
        repaired, failed = module.process_once()

        assert repaired.processed_responses == 1 and not failed
        next_cards = files(module.CARD_OUTBOX)
        assert len(next_cards) == 1
        assert read_json(next_cards[0])["revision"] == 2
        with module.TaskInitiationKernel(
            module.KERNEL_STATE_DIR
        )._store.read_connection() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE kind='response'"
            ).fetchone()[0]
        assert count == 1


def test_shrink_response_retires_old_card_and_publishes_next() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-response-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)

        response = response_payload(card, "shrink", "Still too large")
        write_json(
            module.RESPONSE_INBOX / f"{response['response_id']}.json",
            response,
        )
        summary, failed = module.process_once()

        assert summary.processed_responses == 1 and not failed
        assert (module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json").exists()
        next_cards = files(module.CARD_OUTBOX)
        assert len(next_cards) == 1
        next_card = read_json(next_cards[0])
        assert next_card["revision"] == 2
        assert next_card["tiny_start"]["estimated_minutes"] == 1


def test_expired_card_stays_retired_after_late_receipt_and_replay() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-expiry-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        event_id, card = publish_stuck(module)

        assert module._close_expired_cards(card["expires_at_epoch"] + 1) == 1
        closed = module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json"
        assert closed.exists() and not files(module.CARD_OUTBOX)

        receipt = receipt_payload(card)
        write_json(
            module.RECEIPT_INBOX / f"{receipt['receipt_id']}.json",
            receipt,
        )
        summary, failed = module.process_once()
        assert summary.processed_receipts == 1 and not failed
        assert closed.exists() and not files(module.CARD_OUTBOX)

        # Exact Stuck replay must not resurrect the expired notification.
        write_json(
            module.STUCK_INBOX / f"{event_id}.json",
            stuck_payload(event_id),
        )
        replay, failed = module.process_once()
        assert replay.processed_stuck == 1 and not failed
        assert closed.exists() and not files(module.CARD_OUTBOX)


def test_closed_marker_removes_syncthing_resurrected_card() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-resurrected-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)

        response = response_payload(card, "defer")
        write_json(
            module.RESPONSE_INBOX / f"{response['response_id']}.json",
            response,
        )
        summary, failed = module.process_once()
        assert summary.processed_responses == 1 and not failed

        closed = module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json"
        active = module.CARD_OUTBOX / f"{card['card_id']}.json"
        write_json(active, read_json(closed))

        repaired, failed = module.process_once()

        assert repaired.closed_cards == 1 and not failed
        assert closed.exists() and not active.exists()


def test_missing_description_is_failed_without_late_rebinding() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-unresolved-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        event_id = uid()
        source = module.STUCK_INBOX / f"{event_id}.json"
        write_json(source, stuck_payload(event_id, None))
        summary, failed = module.process_once()

        assert not failed
        assert summary.failed_files == 1
        assert not source.exists()
        errors = files(module.FAILED_ROOT / "stuck", "*.error.json")
        assert "task_description is required" in read_json(errors[0])["error"]


def test_bad_filename_and_partial_files_are_safe() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-filename-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        event_id = uid()
        bad = module.STUCK_INBOX / "wrong-name.json"
        write_json(bad, stuck_payload(event_id))
        temp = module.STUCK_INBOX / f".{event_id}.json"
        write_json(temp, stuck_payload(event_id))
        partial = module.STUCK_INBOX / f"{event_id}.json.tmp"
        partial.write_text("{", encoding="utf-8")

        summary, failed = module.process_once()

        assert not failed
        assert summary.failed_files == 1
        assert not bad.exists()
        assert temp.exists() and partial.exists()
        assert not files(module.CARD_OUTBOX)


def test_queue_symlink_is_rejected_without_following_target() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-symlink-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        event_id = uid()
        outside = root / "outside.json"
        write_json(outside, stuck_payload(event_id))
        source = module.STUCK_INBOX / f"{event_id}.json"
        source.symlink_to(outside)

        summary, failed = module.process_once()

        assert summary.failed_files == 1 and not failed
        assert outside.exists()
        assert not source.exists()
        error_files = files(module.FAILED_ROOT / "stuck", "*.error.json")
        assert "symbolic links are not allowed" in read_json(error_files[0])["error"]
        assert not files(module.CARD_OUTBOX)


def test_receipt_replay_repairs_evidence_without_retiring_card() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-receipt-repair-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)
        receipt = receipt_payload(card)

        # Crash after local reservation, before synced evidence.
        write_json(
            module.RECEIPT_RESERVATIONS / f"{receipt['receipt_id']}.json",
            receipt,
        )
        write_json(
            module.RECEIPT_INBOX / f"{receipt['receipt_id']}.json",
            receipt,
        )
        summary, failed = module.process_once()

        assert summary.processed_receipts == 1 and not failed
        assert (module.CARD_OUTBOX / f"{card['card_id']}.json").exists()
        assert (
            module.RECEIPT_EVENTS_DIR / f"{receipt['receipt_id']}.json"
        ).exists()


def test_receipt_event_recovers_lost_local_reservation() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-receipt-reset-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)
        receipt = receipt_payload(card)
        receipt_path = module.RECEIPT_INBOX / f"{receipt['receipt_id']}.json"
        write_json(receipt_path, receipt)
        module.process_once()

        reservation = module.RECEIPT_RESERVATIONS / f"{receipt['receipt_id']}.json"
        reservation.unlink()
        write_json(receipt_path, receipt)
        replay, failed = module.process_once()

        assert replay.processed_receipts == 1 and not failed
        assert read_json(reservation) == receipt
        assert (module.CARD_OUTBOX / f"{card['card_id']}.json").exists()

        conflicting = dict(receipt)
        conflicting["card_id"] = uid()
        write_json(receipt_path, conflicting)
        conflict_result, failed = module.process_once()
        assert conflict_result.failed_files == 1 and not failed
        assert read_json(reservation) == receipt


def test_one_phone_card_defers_additional_stuck_until_response() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-one-card-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        first_id = uid()
        second_id = uid()
        write_json(
            module.STUCK_INBOX / f"{first_id}.json",
            stuck_payload(first_id, "First task"),
        )
        write_json(
            module.STUCK_INBOX / f"{second_id}.json",
            stuck_payload(second_id, "Second task"),
        )
        summary, failed = module.process_once()

        assert summary.processed_stuck == 1 and summary.deferred_files == 1
        assert not failed and len(files(module.CARD_OUTBOX)) == 1
        assert len(module.TaskInitiationKernel(module.KERNEL_STATE_DIR).list_active()) == 1

        card = read_json(files(module.CARD_OUTBOX)[0])
        response = response_payload(card, "defer")
        write_json(
            module.RESPONSE_INBOX / f"{response['response_id']}.json",
            response,
        )
        retry, failed = module.process_once()

        assert not failed
        assert retry.processed_responses == 1 and retry.processed_stuck == 1
        assert len(files(module.CARD_OUTBOX)) == 1
        assert not files(module.STUCK_INBOX)


def test_response_queue_uses_occurrence_order_for_first_response() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-response-order-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        event_id, card = publish_stuck(module)

        earlier_id = "ffffffff-ffff-4fff-8fff-ffffffffffff"
        later_id = "00000000-0000-4000-8000-000000000000"
        earlier = response_payload(
            card,
            "start",
            response_id=earlier_id,
            occurred_at=card["issued_at_epoch"] + 1,
        )
        later = response_payload(
            card,
            "defer",
            response_id=later_id,
            occurred_at=card["issued_at_epoch"] + 2,
        )
        write_json(module.RESPONSE_INBOX / f"{earlier_id}.json", earlier)
        write_json(module.RESPONSE_INBOX / f"{later_id}.json", later)
        summary, failed = module.process_once()

        assert summary.processed_responses == 1 and summary.failed_files == 1
        assert not failed
        state = module.TaskInitiationKernel(module.KERNEL_STATE_DIR).show(
            event_id, include_sensitive=True
        )
        assert state["aggregate"]["accepted_responses"][0]["user_action"] == "start"
        assert not files(module.CARD_OUTBOX)
        assert (module.CLOSED_CARD_ARCHIVE / f"{card['card_id']}.json").exists()


def test_stuck_queue_uses_occurrence_order_not_uuid_order() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-order-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        earlier_id = "ffffffff-ffff-4fff-8fff-ffffffffffff"
        later_id = "00000000-0000-4000-8000-000000000000"
        now = int(time.time())
        write_json(
            module.STUCK_INBOX / f"{earlier_id}.json",
            stuck_payload(earlier_id, "Earlier", now - 2),
        )
        write_json(
            module.STUCK_INBOX / f"{later_id}.json",
            stuck_payload(later_id, "Later", now - 1),
        )
        summary, failed = module.process_once()

        assert summary.processed_stuck == 1 and not failed
        assert not (module.STUCK_INBOX / f"{earlier_id}.json").exists()
        assert (module.STUCK_INBOX / f"{later_id}.json").exists()
        kernel = module.TaskInitiationKernel(module.KERNEL_STATE_DIR)
        assert kernel.list_active()[0]["event_id"] == earlier_id


def test_multiple_active_card_files_fail_closed() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-multi-card-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        _, card = publish_stuck(module)

        second = dict(card)
        second["card_id"] = uid()
        write_json(
            module.CARD_OUTBOX / f"{second['card_id']}.json", second
        )

        try:
            module.process_once()
        except module.OperationalQueueError as exc:
            assert "multiple active phone Cards" in str(exc)
        else:
            raise AssertionError("multiple active phone Cards were accepted")



def test_non_file_card_entry_fails_closed() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-card-dir-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")
        fake_card_dir = module.CARD_OUTBOX / f"{uid()}.json"
        fake_card_dir.mkdir()

        try:
            module.process_once()
        except module.OperationalQueueError as exc:
            assert "unexpected file in phone Card outbox" in str(exc)
        else:
            raise AssertionError("non-file Card entry was ignored")

def test_local_state_permissions_are_private() -> None:
    with tempfile.TemporaryDirectory(prefix="ti-bridge-modes-") as tmp:
        root = Path(tmp)
        module = load_bridge(root / "AI", root / "local")

        assert module.BRIDGE_STATE_DIR.stat().st_mode & 0o777 == 0o700
        assert module.RECEIPT_RESERVATIONS.stat().st_mode & 0o777 == 0o700
        assert module.LOCAL_EVENTS_DIR.stat().st_mode & 0o777 == 0o700
        assert module.STATUS_JSON.parent == module.BRIDGE_STATE_DIR
        assert not (module.AI_DIR / "state/task-initiation-bridge").exists()
        assert not module.KERNEL_STATE_DIR.exists()


def test_module_is_disabled_and_retry_is_required_for_stability() -> None:
    module_text = BRIDGE_NIX.read_text(encoding="utf-8")
    main_text = MAIN_NIX.read_text(encoding="utf-8")
    vault_text = VAULT_NIX.read_text(encoding="utf-8")

    assert "./task-initiation-bridge" in main_text
    assert "enable = lib.mkDefault false;" in main_text
    assert module_text.count("PathChanged") == 3
    assert "PathExistsGlob" not in module_text
    assert "cfg.enableTimer || cfg.stabilitySeconds == 0" in module_text
    assert "retrySeconds > 0" in module_text
    assert "task-initiation/stuck" in module_text
    assert "task-initiation/responses" in module_text
    assert "task-initiation/receipts" in module_text
    assert "OnUnitActiveSec" in module_text
    assert 'AccuracySec = "5s"' in module_text
    assert "Persistent = true" not in module_text
    assert "cards-closed" in vault_text
    assert "cards-posted" not in vault_text
    assert "state/task-initiation-bridge" not in vault_text


TESTS = [
    test_self_contained_stuck_publishes_one_card,
    test_captured_description_wins_over_later_laptop_session,
    test_stuck_publish_failure_retries_exact_kernel_result,
    test_exact_stuck_replay_does_not_duplicate_active_card,
    test_receipt_records_evidence_but_keeps_card_actionable,
    test_multiple_posting_receipts_for_one_card_are_independent,
    test_response_retire_failure_retries_exact_kernel_result,
    test_shrink_publish_failure_repairs_followup_card,
    test_shrink_response_retires_old_card_and_publishes_next,
    test_expired_card_stays_retired_after_late_receipt_and_replay,
    test_closed_marker_removes_syncthing_resurrected_card,
    test_missing_description_is_failed_without_late_rebinding,
    test_bad_filename_and_partial_files_are_safe,
    test_queue_symlink_is_rejected_without_following_target,
    test_receipt_replay_repairs_evidence_without_retiring_card,
    test_receipt_event_recovers_lost_local_reservation,
    test_one_phone_card_defers_additional_stuck_until_response,
    test_response_queue_uses_occurrence_order_for_first_response,
    test_stuck_queue_uses_occurrence_order_not_uuid_order,
    test_multiple_active_card_files_fail_closed,
    test_non_file_card_entry_fails_closed,
    test_local_state_permissions_are_private,
    test_module_is_disabled_and_retry_is_required_for_stability,
]


if __name__ == "__main__":
    failures = 0
    for test in TESTS:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception as exc:
            failures += 1
            print(f"FAIL {test.__name__}: {exc}")
    if failures:
        raise SystemExit(1)
    print("ALL PASS")

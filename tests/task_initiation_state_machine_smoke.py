"""Generated Hypothesis state-machine coverage for task initiation.

This suite explores bounded command sequences against the real kernel and
SQLite store.  It uses a deliberately small independent model for externally
observable lifecycle state; it does not duplicate aggregate reconstruction or
schema-validation internals.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))

from hypothesis import HealthCheck, settings, strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    precondition,
    rule,
    run_state_machine_as_test,
)

from ai_system.task_initiation_errors import KernelRefusalError
from ai_system.task_initiation_kernel import (
    KernelPolicy,
    ResolutionInput,
    TaskInitiationKernel,
    load_resolution_input,
)
import task_initiation_test_support as support


BASE_EPOCH = 1_700_000_000
TASK_COUNT = 4
REVISION = hashlib.sha256(b"generated-state-machine-revision").hexdigest()
ACTIONS = ("start", "shrink", "blocked", "defer", "dismiss")


def _uuid_factory() -> Callable[[], uuid.UUID]:
    counter = 0

    def factory() -> uuid.UUID:
        nonlocal counter
        counter += 1
        return uuid.UUID(f"00000000-0000-4000-8000-{counter:012d}")

    return factory


@dataclass
class EventModel:
    event_id: str
    task_slot: int
    stuck_payload: dict[str, Any]
    stuck_result: dict[str, Any]
    policy: KernelPolicy
    phase: str = "awaiting_response"
    terminal_status: str | None = None
    current_card: dict[str, Any] | None = None
    revision_count: int = 1
    observation_due_at_epoch: int | None = None
    responses: list[tuple[dict[str, Any], dict[str, Any]]] = field(default_factory=list)
    responded_card_ids: set[str] = field(default_factory=set)


class KernelStateMachine(RuleBasedStateMachine):
    """Bounded generated lifecycle exploration using only public operations."""

    def __init__(self) -> None:
        super().__init__()
        self.state_dir: Path | None = None
        self.kernel: TaskInitiationKernel | None = None
        self.resolution: ResolutionInput | None = None
        self.epoch = BASE_EPOCH
        self.id_factory = _uuid_factory()
        self.policy = self._policy_variant(0)
        self.policy_variant = 0
        self.events: dict[str, EventModel] = {}
        self.used_task_slots: set[int] = set()

    @staticmethod
    def _policy_variant(index: int) -> KernelPolicy:
        if index % 2 == 0:
            return KernelPolicy(
                max_card_revisions=3,
                observation_seconds=240,
                context_ttl_seconds=180,
                card_ttl_seconds=300,
            )
        return KernelPolicy(
            stuck_ttl_seconds=8_000,
            max_future_skew_seconds=120,
            max_card_revisions=2,
            tiny_start_minutes_cap=5,
            start_countdown_seconds_cap=120,
            observation_seconds=360,
            context_ttl_seconds=240,
            card_ttl_seconds=420,
        )

    def _clock(self) -> int:
        return self.epoch

    def _open_kernel(self) -> None:
        assert self.state_dir is not None
        self.kernel = TaskInitiationKernel(
            self.state_dir,
            policy=self.policy,
            clock=self._clock,
            id_factory=self.id_factory,
            busy_timeout_seconds=1.0,
        )

    @initialize()
    def initialize_kernel(self) -> None:
        self.state_dir = Path(tempfile.mkdtemp(prefix="task-init-sm-"))
        self.state_dir.chmod(0o700)
        self._open_kernel()
        assert self.kernel is not None
        assert self.kernel.initialize()["status"] == "initialized"

        tasks = {
            f"Tasks/generated-{slot}.md": {
                "label": f"Generated task {slot}",
                "revision": REVISION,
            }
            for slot in range(TASK_COUNT)
        }
        resolution_path = self.state_dir / "resolution.json"
        resolution_path.write_text(json.dumps({"tasks": tasks}, sort_keys=True))
        self.resolution = load_resolution_input(resolution_path, policy=self.policy)

    def _eligible(self, predicate: Callable[[EventModel], bool]) -> list[EventModel]:
        return [model for model in self.events.values() if predicate(model)]

    def _model_advance(self, model: EventModel) -> None:
        if model.terminal_status is not None:
            return
        if (
            model.phase == "observing"
            and model.observation_due_at_epoch is not None
            and self.epoch >= model.observation_due_at_epoch
        ):
            model.terminal_status = "completed"
            return
        if (
            model.phase == "awaiting_response"
            and model.current_card is not None
            and self.epoch >= model.current_card["expires_at_epoch"]
        ):
            model.phase = "observing"
            model.terminal_status = "expired"

    def _expected_counts(self) -> tuple[int, int, int]:
        interactions = len(self.events)
        responses = sum(len(model.responses) for model in self.events.values())
        cards = sum(model.revision_count for model in self.events.values())
        return interactions, interactions + responses, cards

    def _sqlite_counts(self) -> tuple[int, int, int]:
        assert self.state_dir is not None
        conn = sqlite3.connect(self.state_dir / "kernel.sqlite3")
        try:
            return (
                conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM card_index").fetchone()[0],
            )
        finally:
            conn.close()

    @precondition(lambda self: len(self.used_task_slots) < TASK_COUNT)
    @rule()
    def ingest_new_stuck(self) -> None:
        slot = min(set(range(TASK_COUNT)) - self.used_task_slots)
        assert self.kernel is not None and self.resolution is not None
        event_id = str(self.id_factory())
        payload = {
            "schema_version": "task_initiation_stuck.v1",
            "event_id": event_id,
            "source": "tasker",
            "occurred_at_epoch": self.epoch - 1,
            "task_description": f"Generated task {slot}",
            "task_ref": {
                "source": "tasknotes",
                "ref": f"Tasks/generated-{slot}.md",
            },
        }
        operation = self.kernel.ingest_stuck(payload, resolution=self.resolution)
        assert operation.replay is False
        assert operation.result["status"] == "card_published"
        card = operation.result["card"]
        assert card["revision"] == 1
        self.events[event_id] = EventModel(
            event_id=event_id,
            task_slot=slot,
            stuck_payload=dict(payload),
            stuck_result=operation.result,
            policy=self.policy,
            current_card=card,
        )
        self.used_task_slots.add(slot)

    @precondition(lambda self: bool(self.events))
    @rule(index=st.integers(min_value=0, max_value=100))
    def replay_stuck(self, index: int) -> None:
        assert self.kernel is not None and self.resolution is not None
        model = list(self.events.values())[index % len(self.events)]
        before = self._sqlite_counts()
        replay = self.kernel.ingest_stuck(
            dict(model.stuck_payload), resolution=self.resolution
        )
        assert replay.replay is True
        assert replay.result == model.stuck_result
        assert self._sqlite_counts() == before

    def _respondable(self) -> list[EventModel]:
        return self._eligible(
            lambda model: model.terminal_status is None
            and model.phase == "awaiting_response"
            and model.current_card is not None
            and model.current_card["card_id"] not in model.responded_card_ids
            and self.epoch < model.current_card["expires_at_epoch"]
        )

    @precondition(lambda self: bool(self._respondable()))
    @rule(
        index=st.integers(min_value=0, max_value=100),
        action=st.sampled_from(ACTIONS),
    )
    def respond(self, index: int, action: str) -> None:
        assert self.kernel is not None and self.resolution is not None
        candidates = self._respondable()
        model = candidates[index % len(candidates)]
        assert model.current_card is not None
        card = model.current_card
        payload = {
            "schema_version": "task_initiation_response.v1",
            "response_id": str(self.id_factory()),
            "card_id": card["card_id"],
            "action": action,
            "detail": f"generated {action} detail" if action in {"shrink", "blocked"} else None,
            "occurred_at_epoch": self.epoch,
        }
        operation = self.kernel.respond(payload, resolution=self.resolution)
        assert operation.replay is False
        result = operation.result
        assert result["status"] == "accepted"
        assert result["action"] == action
        assert result["revision"] == model.revision_count

        model.responded_card_ids.add(card["card_id"])
        model.responses.append((dict(payload), result))

        if action == "start":
            assert result["phase"] == "observing"
            assert result["terminal_status"] is None
            assert result["next_card"] is None
            model.phase = "observing"
            model.observation_due_at_epoch = self.epoch + model.policy.observation_seconds
        elif action in {"defer", "dismiss"}:
            assert result["phase"] == "observing"
            assert result["terminal_status"] == "completed"
            assert result["next_card"] is None
            model.phase = "observing"
            model.terminal_status = "completed"
        elif model.revision_count >= model.policy.max_card_revisions:
            assert result["phase"] == "observing"
            assert result["terminal_status"] == "completed"
            assert result["next_card"] is None
            model.phase = "observing"
            model.terminal_status = "completed"
        else:
            next_card = result["next_card"]
            assert next_card is not None
            assert next_card["revision"] == model.revision_count + 1
            assert result["phase"] == "awaiting_response"
            assert result["terminal_status"] is None
            model.revision_count += 1
            model.current_card = next_card
            model.phase = "awaiting_response"

    def _response_records(self) -> list[tuple[EventModel, dict[str, Any], dict[str, Any]]]:
        records: list[tuple[EventModel, dict[str, Any], dict[str, Any]]] = []
        for model in self.events.values():
            for payload, result in model.responses:
                records.append((model, payload, result))
        return records

    @precondition(lambda self: bool(self._response_records()))
    @rule(index=st.integers(min_value=0, max_value=100))
    def replay_response(self, index: int) -> None:
        assert self.kernel is not None and self.resolution is not None
        records = self._response_records()
        _model, payload, expected_result = records[index % len(records)]
        before = self._sqlite_counts()
        replay = self.kernel.respond(dict(payload), resolution=self.resolution)
        assert replay.replay is True
        assert replay.result == expected_result
        assert self._sqlite_counts() == before

    @precondition(lambda self: bool(self._response_records()))
    @rule(index=st.integers(min_value=0, max_value=100))
    def conflicting_second_response_is_refused(self, index: int) -> None:
        assert self.kernel is not None and self.resolution is not None
        records = self._response_records()
        _model, previous, _result = records[index % len(records)]
        conflict = dict(previous)
        conflict["response_id"] = str(self.id_factory())
        conflict["action"] = "dismiss" if previous["action"] != "dismiss" else "defer"
        conflict["detail"] = None
        before = self._sqlite_counts()
        try:
            self.kernel.respond(conflict, resolution=self.resolution)
        except KernelRefusalError:
            pass
        else:
            raise AssertionError("a second distinct response to one Card was accepted")
        # A refused response still advances authoritative time before the
        # first-response/stale-card check, so mirror any resulting expiry.
        self._model_advance(_model)
        assert self._sqlite_counts() == before

    @rule(seconds=st.integers(min_value=1, max_value=600))
    def advance_clock(self, seconds: int) -> None:
        self.epoch += seconds

    @rule()
    def reconcile(self) -> None:
        assert self.kernel is not None
        result = self.kernel.reconcile()
        assert result["ok"] is True
        for model in self.events.values():
            self._model_advance(model)

    def _expired_unreconciled(self) -> list[EventModel]:
        return self._eligible(
            lambda model: model.terminal_status is None
            and model.phase == "awaiting_response"
            and model.current_card is not None
            and self.epoch >= model.current_card["expires_at_epoch"]
        )

    @precondition(lambda self: bool(self._expired_unreconciled()))
    @rule(index=st.integers(min_value=0, max_value=100))
    def expired_response_refuses_and_commits_expiry(self, index: int) -> None:
        assert self.kernel is not None and self.resolution is not None
        candidates = self._expired_unreconciled()
        model = candidates[index % len(candidates)]
        assert model.current_card is not None
        payload = {
            "schema_version": "task_initiation_response.v1",
            "response_id": str(self.id_factory()),
            "card_id": model.current_card["card_id"],
            "action": "start",
            "detail": None,
            "occurred_at_epoch": self.epoch,
        }
        before = self._sqlite_counts()
        try:
            self.kernel.respond(payload, resolution=self.resolution)
        except KernelRefusalError:
            pass
        else:
            raise AssertionError("response to expired Card was accepted")
        self._model_advance(model)
        assert model.terminal_status == "expired"
        assert self._sqlite_counts() == before

    @rule()
    def restart_same_policy(self) -> None:
        self._open_kernel()
        assert self.kernel is not None
        assert self.kernel.check_database()["status"] == "ok"

    @rule()
    def restart_different_policy(self) -> None:
        self.policy_variant += 1
        self.policy = self._policy_variant(self.policy_variant)
        self._open_kernel()
        assert self.kernel is not None
        assert self.kernel.check_database()["status"] == "ok"

    @rule()
    def explicit_database_check(self) -> None:
        assert self.kernel is not None
        check = self.kernel.check_database()
        expected_interactions, expected_messages, _cards = self._expected_counts()
        assert check["status"] == "ok"
        assert check["interaction_count"] == expected_interactions
        assert check["message_count"] == expected_messages

    @invariant()
    def public_state_matches_model(self) -> None:
        if self.kernel is None:
            return
        for model in self.events.values():
            shown = self.kernel.show(model.event_id, include_sensitive=True)
            aggregate = shown["aggregate"]
            assert shown["phase"] == model.phase
            assert shown["terminal_status"] == model.terminal_status
            assert aggregate["current_revision"] == model.revision_count
            assert [revision["revision"] for revision in aggregate["revisions"]] == list(
                range(1, model.revision_count + 1)
            )
            assert len(aggregate["accepted_responses"]) == len(model.responses)
            accepted_cards = [item["card_id"] for item in aggregate["accepted_responses"]]
            assert len(accepted_cards) == len(set(accepted_cards))
            if model.current_card is not None:
                assert aggregate["revisions"][-1]["card_id"] == model.current_card["card_id"]

    @invariant()
    def active_projection_matches_model(self) -> None:
        if self.kernel is None:
            return
        expected = sorted(
            model.event_id
            for model in self.events.values()
            if model.terminal_status is None
        )
        actual = sorted(item["event_id"] for item in self.kernel.list_active())
        assert actual == expected

    @invariant()
    def persisted_row_counts_match_model(self) -> None:
        if self.state_dir is None:
            return
        assert self._sqlite_counts() == self._expected_counts()

    def teardown(self) -> None:
        try:
            if self.kernel is not None:
                final = self.kernel.check_database()
                assert final["status"] == "ok"
        finally:
            if self.state_dir is not None:
                shutil.rmtree(self.state_dir, ignore_errors=True)


def test_generated_state_machine() -> None:
    run_state_machine_as_test(
        KernelStateMachine,
        settings=settings(
            max_examples=10,
            stateful_step_count=18,
            deadline=None,
            derandomize=True,
            database=None,
            print_blob=True,
            suppress_health_check=[HealthCheck.too_slow],
        ),
    )
    support.check("generated state-machine exploration completed", True)


if __name__ == "__main__":
    print("=== generated state-machine tests ===")
    test_generated_state_machine()
    print()
    support.finish("state_machine_smoke")

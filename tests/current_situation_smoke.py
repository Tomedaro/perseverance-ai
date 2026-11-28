#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from ai_system.current_situation import (
    CurrentSituationPolicy,
    build_current_situation,
    build_current_situation_from_ai_dir,
)

NOW = 1_800_000_000


def P(**kw):
    base = dict(
        version="test",
        max_active_session_age_seconds=600,
        desktop_freshness_seconds=120,
        phone_freshness_seconds=120,
        anki_state_freshness_seconds=300,
        phone_lookback_seconds=3600,
        max_future_skew_seconds=30,
        max_plan_candidates=4,
        max_phone_events=8,
        max_json_bytes=1024,
        max_phone_log_bytes=4096,
        max_phone_log_files=2,
    )
    base.update(kw)
    return CurrentSituationPolicy(**base)


def session(**kw):
    value = {
        "session_id": "s-current",
        "status": "active",
        "task": "Review Anki",
        "mode": "anki",
        "started_at": NOW - 100,
        "planned_end_at": NOW + 100,
    }
    value.update(kw)
    return value


def desktop(**kw):
    value = {
        "updated_at": NOW - 10,
        "verdict": "unknown",
        "reason": "No strong rule matched.",
        "session_id": "s-current",
        "app": "Firefox",
        "title": "Reference",
        "afk": "not-afk",
        "window_event_stale": False,
        "afk_event_stale": False,
    }
    value.update(kw)
    return value


def event(name, epoch):
    return {"event": name, "timestamp_epoch": epoch, "source": "tasker", "device": "phone"}


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def write_jsonl(path: Path, values) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(v) + "\n" for v in values), encoding="utf-8")


def digest(root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(root.rglob("*"), key=str) if root.exists() else []:
        h.update(str(path.relative_to(root)).encode())
        if path.is_symlink():
            h.update(b"L" + str(path.readlink()).encode())
        elif path.is_file():
            h.update(b"F" + path.read_bytes())
        else:
            h.update(b"D")
    return h.hexdigest()


def test_empty_is_unresolved_not_no_plan():
    x = build_current_situation(as_of_epoch=NOW, policy=P())
    assert x["declared_intent"]["resolution_status"] == "unresolved"
    assert x["activity_relation"]["status"] == "not_applicable"
    assert x["observations"]["desktop"]["availability"] == "unavailable"


def test_active_session_is_explicit_and_terminal_sessions_are_ignored():
    x = build_current_situation(active_session=session(), as_of_epoch=NOW, policy=P())
    assert x["declared_intent"]["source"] == "active_session"
    assert x["declared_intent"]["confidence"] == "explicit"
    for status in ("completed", "abandoned", "paused", "interrupted"):
        y = build_current_situation(active_session=session(status=status), as_of_epoch=NOW, policy=P())
        assert y["declared_intent"]["resolution_status"] == "unresolved"


def test_session_overrun_is_stale_but_still_resolved():
    x = build_current_situation(active_session=session(planned_end_at=NOW - 1), as_of_epoch=NOW, policy=P())
    assert x["declared_intent"]["resolution_status"] == "resolved"
    assert x["declared_intent"]["freshness"] == "stale"
    assert "active_session_past_planned_end" in x["warnings"]
    y = build_current_situation(active_session=session(planned_end_at=NOW), as_of_epoch=NOW, policy=P())
    assert y["declared_intent"]["freshness"] == "fresh"


def test_session_without_end_is_bounded_by_age_and_missing_start_is_unknown():
    stale = build_current_situation(
        active_session=session(started_at=NOW - 601, planned_end_at=None),
        as_of_epoch=NOW,
        policy=P(),
    )
    assert stale["declared_intent"]["resolution_status"] == "resolved"
    assert stale["declared_intent"]["freshness"] == "stale"
    assert "active_session_age_exceeds_policy" in stale["warnings"]

    unknown = build_current_situation(
        active_session=session(started_at=None, planned_end_at=None),
        as_of_epoch=NOW,
        policy=P(),
    )
    assert unknown["declared_intent"]["resolution_status"] == "resolved"
    assert unknown["declared_intent"]["freshness"] == "unknown"
    assert "active_session_missing_or_invalid_start" in unknown["warnings"]


def test_plan_requires_explicit_interval_and_overlap_is_ambiguous():
    date_only = build_current_situation(
        plan_candidates=[{"label": "Math", "scheduled": "2027-01-15"}], as_of_epoch=NOW, policy=P()
    )
    assert date_only["declared_intent"]["resolution_status"] == "unresolved"
    assert "plan_candidate_without_explicit_interval_ignored" in date_only["warnings"]
    overlap = build_current_situation(
        plan_candidates=[
            {"label": "Math", "valid_from_epoch": NOW - 10, "valid_until_epoch": NOW + 10},
            {"label": "French", "valid_from_epoch": NOW - 20, "valid_until_epoch": NOW + 20},
        ], as_of_epoch=NOW, policy=P()
    )
    assert overlap["declared_intent"]["resolution_status"] == "ambiguous"
    assert overlap["activity_relation"]["status"] == "not_applicable"


def test_session_precedence_and_conflicting_declarations():
    plan = {"label": "Plan", "valid_from_epoch": NOW - 5,
            "valid_until_epoch": NOW + 5, "declared_at_epoch": NOW - 200,
            "identity": "entry", "task_id": "plan"}
    def project(active, candidate):
        return build_current_situation(active_session=active, plan_candidates=[candidate],
                                       as_of_epoch=NOW, policy=P())["declared_intent"]
    assert project(session(task="Explicit now"), plan)["label"] == "Explicit now"
    newer = dict(plan, declared_at_epoch=NOW - 50)
    assert project(session(), newer)["resolution_status"] == "ambiguous"
    assert project(session(started_at=NOW - 700), newer)["label"] == "Plan"
    assert project(session(started_at=NOW + 1), newer)["label"] == "Plan"
    assert project(session(started_at=None), newer)["label"] == "Plan"


def test_same_task_dedup_preserves_provenance_and_overflow_fails_closed():
    plan = {"label": "Task", "valid_from_epoch": NOW - 5,
            "valid_until_epoch": NOW + 5, "task_id": "task", "identity": "one"}
    same = dict(plan, identity="two", source="timeblock")
    x = build_current_situation(plan_candidates=[plan, same], as_of_epoch=NOW, policy=P())
    assert x["declared_intent"]["resolution_status"] == "resolved"
    assert {c["identity"] for c in x["declared_intent"]["candidates"]} == {"one", "two"}
    other = dict(plan, task_id="other")
    assert build_current_situation(plan_candidates=[plan, same, other], as_of_epoch=NOW,
                                   policy=P())["declared_intent"]["resolution_status"] == "ambiguous"
    x = build_current_situation(plan_candidates=[plan] * 5, as_of_epoch=NOW, policy=P())
    assert x["declared_intent"]["resolution_status"] == "unresolved"
    assert "plan_candidates_truncated" in x["warnings"]


def test_desktop_idle_is_observation_not_relation():
    x = build_current_situation(
        active_session=session(mode="writing"), desktop_snapshot=desktop(afk="afk", verdict="idle", app="", title=""),
        as_of_epoch=NOW, policy=P(),
    )
    assert x["observations"]["desktop"]["activity_state"] == "idle"
    assert x["activity_relation"]["status"] == "ambiguous"


def test_stale_desktop_does_not_classify_relation():
    x = build_current_situation(
        active_session=session(mode="writing"), desktop_snapshot=desktop(updated_at=NOW - 121, verdict="off_task", app="Steam"),
        as_of_epoch=NOW, policy=P(),
    )
    assert x["observations"]["desktop"]["availability"] == "stale"
    assert x["activity_relation"]["status"] == "ambiguous"


def test_coach_off_task_is_advisory_and_session_bound():
    x = build_current_situation(
        active_session=session(mode="writing"), desktop_snapshot=desktop(verdict="off_task", app="Steam"),
        as_of_epoch=NOW, policy=P(),
    )
    assert x["activity_relation"] == {
        "status": "likely_diverged", "confidence": "moderate",
        "basis": ["matching_coach_off_task_advisory"],
    }
    y = build_current_situation(
        active_session=session(mode="writing"), desktop_snapshot=desktop(verdict="off_task", session_id="old"),
        as_of_epoch=NOW, policy=P(),
    )
    assert y["activity_relation"]["status"] == "ambiguous"
    assert "desktop_coach_session_mismatch_ignored" in y["warnings"]


def test_coach_on_task_generic_browser_is_not_strong_alignment():
    x = build_current_situation(
        active_session=session(mode="writing"), desktop_snapshot=desktop(verdict="on_task", app="Firefox", title="Generic"),
        as_of_epoch=NOW, policy=P(),
    )
    assert x["activity_relation"]["status"] == "ambiguous"
    assert x["activity_relation"]["confidence"] == "weak"


def test_anki_open_is_strong_only_for_structured_anki_intent():
    x = build_current_situation(
        active_session=session(), phone_events=[event("opened_ankidroid", NOW - 5)], as_of_epoch=NOW, policy=P()
    )
    assert x["activity_relation"]["status"] == "aligned"
    assert x["activity_relation"]["confidence"] == "strong"
    y = build_current_situation(
        active_session=session(task="Read about Anki", mode="reading"),
        phone_events=[event("opened_ankidroid", NOW - 5)], as_of_epoch=NOW, policy=P(),
    )
    assert y["activity_relation"]["status"] == "ambiguous"


def test_phone_replay_uses_occurrence_time_and_close_wins_when_later():
    x = build_current_situation(
        phone_events=[event("closed_ankidroid", NOW - 5), event("opened_ankidroid", NOW - 10)],
        as_of_epoch=NOW, policy=P(),
    )
    assert x["observations"]["phone"]["anki"]["state"] == "closed"
    assert x["observations"]["phone"]["anki"]["producer"] == "tasker"
    assert x["observations"]["phone"]["anki"]["device"] == "phone"


def test_phone_latest_event_freshness_is_separate_from_anki_state_freshness():
    x = build_current_situation(
        active_session=session(),
        phone_events=[
            event("opened_ankidroid", NOW - 301),
            event("opened_obsidian_app", NOW - 5),
        ],
        as_of_epoch=NOW,
        policy=P(),
    )
    phone = x["observations"]["phone"]
    assert phone["availability"] == "fresh"
    assert phone["latest_event"]["name"] == "opened_obsidian_app"
    assert phone["latest_event"]["availability"] == "fresh"
    assert phone["anki"]["state"] == "unknown"
    assert phone["anki"]["availability"] == "stale"
    assert x["activity_relation"]["status"] == "ambiguous"


def test_same_timestamp_anki_conflict_is_unknown():
    x = build_current_situation(
        phone_events=[event("opened_ankidroid", NOW - 5), event("closed_ankidroid", NOW - 5)],
        as_of_epoch=NOW, policy=P(),
    )
    assert x["observations"]["phone"]["anki"]["state"] == "unknown"
    assert "phone_anki_same_timestamp_conflict" in x["warnings"]


def test_stale_open_expires_and_future_event_is_ignored():
    x = build_current_situation(
        active_session=session(), phone_events=[event("opened_ankidroid", NOW - 301)], as_of_epoch=NOW, policy=P()
    )
    assert x["observations"]["phone"]["anki"]["state"] == "unknown"
    y = build_current_situation(
        phone_events=[event("opened_ankidroid", NOW + 31)], as_of_epoch=NOW, policy=P()
    )
    assert y["observations"]["phone"]["availability"] == "unavailable"
    assert "phone_event_exceeds_future_skew" in y["warnings"]


def test_specific_phone_alignment_beats_coarse_desktop_off_task():
    x = build_current_situation(
        active_session=session(), desktop_snapshot=desktop(verdict="off_task", app="Steam"),
        phone_events=[event("opened_ankidroid", NOW - 5)], as_of_epoch=NOW, policy=P(),
    )
    assert x["activity_relation"]["status"] == "aligned"


def test_phone_event_bound_is_explicit():
    events = [event("opened_obsidian_app", NOW - 20 + i) for i in range(20)]
    x = build_current_situation(phone_events=events, as_of_epoch=NOW, policy=P(max_phone_events=4))
    assert "phone_events_truncated" in x["warnings"]


def test_same_inputs_as_of_policy_are_deterministic_and_policy_matters():
    kwargs = dict(active_session=session(), phone_events=[event("opened_ankidroid", NOW - 100)], as_of_epoch=NOW)
    p1 = P(version="a", anki_state_freshness_seconds=101)
    assert build_current_situation(policy=p1, **kwargs) == build_current_situation(policy=p1, **kwargs)
    fresh = build_current_situation(policy=p1, **kwargs)
    stale = build_current_situation(policy=P(version="b", anki_state_freshness_seconds=99), **kwargs)
    assert fresh["activity_relation"]["status"] == "aligned"
    assert stale["activity_relation"]["status"] == "ambiguous"


def test_adapter_missing_or_corrupt_optional_inputs_are_nonfatal():
    with tempfile.TemporaryDirectory() as tmp:
        ai = Path(tmp) / "AI"
        write_json(ai / "state/session/current.json", session())
        bad = ai / "state/desktop/now.json"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text("{bad", encoding="utf-8")
        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert x["declared_intent"]["resolution_status"] == "resolved"
        assert "desktop_now_invalid_json" in x["warnings"]


def test_adapter_bounds_bytes_and_log_files():
    with tempfile.TemporaryDirectory() as tmp:
        ai = Path(tmp) / "AI"
        path = ai / "state/session/current.json"
        path.parent.mkdir(parents=True)
        path.write_text("x" * 65, encoding="utf-8")
        for day in ("2027-01-13", "2027-01-14"):
            write_jsonl(ai / f"events/phone/{day}.jsonl", [event("opened_obsidian_app", NOW - 5)])
        large = ai / "events/phone/2027-01-15.jsonl"
        large.write_text("x" * 65, encoding="utf-8")
        x = build_current_situation_from_ai_dir(
            ai, as_of_epoch=NOW, policy=P(max_json_bytes=64, max_phone_log_bytes=64, max_phone_log_files=2)
        )
        assert "active_session_too_large" in x["warnings"]
        assert "phone_log_files_truncated" in x["warnings"]
        assert "phone_log_too_large" in x["warnings"]


def test_adapter_refuses_symlink_sources_nonfatally():
    with tempfile.TemporaryDirectory() as tmp:
        root, ai = Path(tmp), Path(tmp) / "AI"
        outside = root / "outside.json"
        write_json(outside, session())
        source = ai / "state/session/current.json"
        source.parent.mkdir(parents=True)
        source.symlink_to(outside)
        phone_dir = ai / "events/phone"
        phone_dir.mkdir(parents=True)
        log = root / "outside.jsonl"
        write_jsonl(log, [event("opened_ankidroid", NOW - 1)])
        (phone_dir / "2027-01-15.jsonl").symlink_to(log)
        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert "active_session_symlink_refused" in x["warnings"]
        assert "phone_log_symlink_refused" in x["warnings"]


def test_adapter_refuses_intermediate_symlink_components():
    with tempfile.TemporaryDirectory() as tmp:
        root, ai = Path(tmp), Path(tmp) / "AI"
        outside_state = root / "outside-state"
        write_json(outside_state / "session/current.json", session())
        (ai / "state").mkdir(parents=True)
        (ai / "state/session").symlink_to(outside_state / "session", target_is_directory=True)

        outside_events = root / "outside-events"
        write_jsonl(outside_events / "phone/2027-01-15.jsonl", [event("opened_ankidroid", NOW - 1)])
        (ai / "events").symlink_to(outside_events, target_is_directory=True)

        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert "active_session_path_component_symlink_refused" in x["warnings"]
        assert "phone_events_directory_path_component_symlink_refused" in x["warnings"]
        assert x["declared_intent"]["resolution_status"] == "unresolved"
        assert x["observations"]["phone"]["availability"] == "unavailable"


def test_adapter_ignores_hidden_partial_and_unexpected_logs():
    with tempfile.TemporaryDirectory() as tmp:
        ai = Path(tmp) / "AI"
        for name in (".2027-01-15.jsonl", "2027-01-15.partial", "README.md"):
            write_jsonl(ai / f"events/phone/{name}", [event("opened_ankidroid", NOW - 1)])
        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert x["observations"]["phone"]["availability"] == "unavailable"


def test_adapter_is_read_only():
    with tempfile.TemporaryDirectory() as tmp:
        ai = Path(tmp) / "AI"
        write_json(ai / "state/session/current.json", session())
        write_json(ai / "state/desktop/now.json", desktop())
        write_jsonl(ai / "events/phone/2027-01-15.jsonl", [event("opened_ankidroid", NOW - 5)])
        before = digest(ai)
        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert digest(ai) == before
        assert x["activity_relation"]["status"] == "aligned"


def test_adapter_does_not_treat_obsidian_snapshot_as_schedule_authority():
    with tempfile.TemporaryDirectory() as tmp:
        ai = Path(tmp) / "AI"
        write_json(ai / "state/obsidian/context.json", {
            "open_tasks": [{"text": "Scheduled", "scheduled": "2027-01-15"}]
        })
        x = build_current_situation_from_ai_dir(ai, as_of_epoch=NOW, policy=P())
        assert x["declared_intent"]["resolution_status"] == "unresolved"




def main():
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

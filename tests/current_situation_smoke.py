#!/usr/bin/env python3
from __future__ import annotations

from ai_system.current_situation import CurrentSituationPolicy, build_current_situation

NOW = 1_800_000_000


def plan(label: str, start: int = -10, end: int = 10, **more) -> dict:
    return {"label": label, "valid_from_epoch": NOW + start, "valid_until_epoch": NOW + end, **more}


def intent(*candidates: dict, **more) -> dict:
    return build_current_situation(as_of_epoch=NOW, plan_candidates=candidates, **more)["declared_intent"]


def test_only_a_plan_with_a_start_and_an_end_around_now_is_current():
    for candidates in ([], [{"label": "Math", "scheduled": "2027-01-15"}], [plan("Math", 1, 10)], [plan("Math", -10, 0)], [plan("")]):
        assert intent(*candidates)["resolution_status"] == "unresolved", candidates
    assert intent(plan("Math", 0, 1))["label"] == "Math"


def test_two_tasks_at_once_are_never_chosen_between():
    found = intent(plan("Math"), plan("French", -20, 20))
    assert found["resolution_status"] == "ambiguous" and [c["label"] for c in found["candidates"]] == ["French", "Math"], found


def test_one_task_shown_twice_is_one_plan_and_too_many_are_refused():
    first, second = plan("Task", task_id="task", identity="one"), plan("Task", task_id="task", identity="two", source="timeblock")
    found = intent(first, second)
    assert found["resolution_status"] == "resolved" and {c["identity"] for c in found["candidates"]} == {"one", "two"}
    assert intent(first, second, plan("Task", task_id="other"))["resolution_status"] == "ambiguous"
    many = build_current_situation(as_of_epoch=NOW, plan_candidates=[first] * 5, policy=CurrentSituationPolicy(max_plan_candidates=4))
    assert many["declared_intent"]["resolution_status"] == "unresolved" and "plan_candidates_truncated" in many["warnings"]


def test_old_or_missing_activity_is_not_read_as_idle():
    def desktop(**snapshot) -> tuple[str, str]:
        found = build_current_situation(as_of_epoch=NOW, desktop_snapshot=snapshot)["observations"]["desktop"]
        return found["availability"], found["activity_state"]
    assert desktop() == ("unavailable", "unknown")
    assert desktop(updated_at=NOW, afk="afk") == ("fresh", "idle")
    assert desktop(updated_at=NOW, afk="not-afk", app="Zen") == ("fresh", "active")
    assert desktop(updated_at=NOW, afk="afk", afk_event_stale=True, app="Zen", window_event_stale=True) == ("fresh", "unknown")
    assert desktop(updated_at=NOW - 181, afk="afk") == ("stale", "unknown") == desktop(updated_at=NOW + 301, afk="afk")


def main() -> None:
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()

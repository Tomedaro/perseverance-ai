#!/usr/bin/env python3
"""Planning reminders: shown only while useful; a click opens the planner, nothing else happens."""
from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ai_system.reminders import is_due, remind

ZONE = ZoneInfo("Europe/Paris")


def at(hour, minute=0, day=2):
    return datetime(2026, 12, day, hour, minute, tzinfo=ZONE)


def session(log_dir: Path, when: datetime) -> None:
    (log_dir / f"{when:%Y-%m-%dT%H%M%S}.jsonl").write_text("", encoding="utf-8")


def tool(folder: Path, name: str, body: str) -> Path:
    path = folder / name
    path.write_text(f"#!{os.path.realpath(shutil.which('bash'))}\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_morning_due_only_before_noon_without_a_session_today():
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp)
        session(logs, at(20, day=1))  # yesterday does not count
        assert is_due("morning", at(9), logs) and is_due("morning", at(11, 59), logs)
        assert not is_due("morning", at(12), logs)
        session(logs, at(7, 30))
        assert not is_due("morning", at(9), logs)


def test_evening_due_from_18_unless_already_checked_in_this_evening():
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp)
        session(logs, at(9))  # a morning session does not replace the check-in
        assert not is_due("evening", at(17, 59), logs) and is_due("evening", at(19), logs)
        session(logs, at(18, 30))
        assert not is_due("evening", at(19), logs)
        (logs / "2026-12-02Tgarbage.jsonl").write_text("", encoding="utf-8")
        assert not is_due("evening", at(20), logs)


def test_a_closed_day_needs_no_evening_reminder():
    with tempfile.TemporaryDirectory() as tmp:
        logs, days = Path(tmp) / "planning", Path(tmp) / "day/days.json"
        logs.mkdir()
        days.parent.mkdir()
        for closed, evening in ((["2026-12-02"], False), (["2026-12-01"], True)):
            days.write_text(json.dumps({"closed": closed}), encoding="utf-8")
            assert is_due("morning", at(9), logs) and is_due("evening", at(19), logs) == evening, closed


def test_a_kept_day_needs_no_reminder():
    with tempfile.TemporaryDirectory() as tmp:
        logs, days = Path(tmp) / "planning", Path(tmp) / "day/days.json"
        logs.mkdir()
        days.parent.mkdir()
        for kept, morning, evening in ((["2026-12-02"], False, True), (["2026-12-03"], True, False), ([], True, True)):
            days.write_text(json.dumps({"kept": kept}), encoding="utf-8")
            assert (is_due("morning", at(9), logs), is_due("evening", at(19), logs)) == (morning, evening), kept
        for broken in ("{", "[]", '{"kept": 1}'):
            days.write_text(broken, encoding="utf-8")
            assert is_due("morning", at(9), logs), broken


def test_click_opens_planner_dismiss_and_skip_do_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        logs = root / "logs"
        logs.mkdir()
        marker = root / "opened"
        opener = tool(root, "open", f"touch {marker}")
        seen = root / "notify-args"
        clicked = tool(root, "click", f'printf "%s\\n" "$@" > {seen}; echo open')
        ignored = tool(root, "ignore", "echo")
        assert remind("morning", now=at(9), log_dir=logs, open_command=str(opener), notify=str(ignored)) == "dismissed"
        assert remind("morning", now=at(13), log_dir=logs, open_command=str(opener), notify=str(clicked)) == "skipped"
        assert not seen.exists() and not marker.exists()
        assert remind("morning", now=at(9), log_dir=logs, open_command=str(opener), notify=str(clicked)) == "opened"
        args = seen.read_text(encoding="utf-8").splitlines()
        assert "--action=open=Plan now" in args and "--wait" in args and "Plan your day" in args
        for _ in range(50):
            if marker.exists():
                break
            time.sleep(0.05)
        assert marker.exists()
        assert list(logs.iterdir()) == [], "a reminder must not create planning sessions"


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

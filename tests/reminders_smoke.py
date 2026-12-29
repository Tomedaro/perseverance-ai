#!/usr/bin/env python3
"""Planning reminders: shown only while useful; a click runs the command, nothing else happens."""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ai_system.reminders import is_due, mark_planned, planned_days, remind

ZONE = ZoneInfo("Europe/Paris")


def at(hour, minute=0, day=2):
    return datetime(2026, 12, day, hour, minute, tzinfo=ZONE)


def tool(folder: Path, name: str, body: str) -> Path:
    path = folder / name
    path.write_text(f"#!{os.path.realpath(shutil.which('bash'))}\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_it_comes_before_noon_until_something_was_put_on_today():
    with tempfile.TemporaryDirectory() as tmp:
        base, days = Path(tmp), Path(tmp) / "day/days.json"
        assert is_due("morning", at(9), base) and is_due("morning", at(11, 59), base) and not is_due("morning", at(12), base)
        mark_planned(base, "2026-12-03")
        assert is_due("morning", at(9), base)
        mark_planned(base, "2026-12-02"), mark_planned(base, "2026-12-02")
        assert not is_due("morning", at(9), base) and planned_days(base) == ["2026-12-03", "2026-12-02"]
        for broken in ("{", "[]", '{"kept": 1}'):
            days.write_text(broken, encoding="utf-8")
            assert is_due("morning", at(9), base), broken


def test_a_click_runs_the_command_dismiss_and_skip_do_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        marker = root / "opened"
        opener = tool(root, "open", f"touch {marker}")
        seen = root / "notify-args"
        clicked = tool(root, "click", f'printf "%s\\n" "$@" > {seen}; echo open')
        ignored = tool(root, "ignore", "echo")
        assert remind("morning", now=at(9), base=root / "state", open_command=str(opener), notify=str(ignored)) == "dismissed"
        assert remind("morning", now=at(13), base=root / "state", open_command=str(opener), notify=str(clicked)) == "skipped"
        assert not seen.exists() and not marker.exists()
        assert remind("morning", now=at(9), base=root / "state", open_command=str(opener), notify=str(clicked)) == "opened"
        args = seen.read_text(encoding="utf-8").splitlines()
        assert "--action=open=Plan now" in args and "--wait" in args and "Plan your day" in args
        for _ in range(50):
            if marker.exists():
                break
            time.sleep(0.05)
        assert marker.exists()


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

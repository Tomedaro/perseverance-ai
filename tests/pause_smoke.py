#!/usr/bin/env python3
"""The pause before a site (ADR 0021): when there is something to offer instead, and what is counted."""
from __future__ import annotations

import json
import stat
import tempfile
from datetime import timedelta
from pathlib import Path

from ai_system import kits, pause, resume
from tasknotes_reader_smoke import NOW

ID = "task:Tasks/anki.md"
KIT = {"french": kits.Kit(("French",), (kits.Step("app", "anki.desktop", "Anki"),))}


def snapshot(*entries, complete=True, **task) -> dict:
    found = {"id": "a", "path": "Tasks/anki.md", "title": "Anki", "status": "open", "timeEstimate": 60, "projects": ["French"], **task}
    return {"complete": complete, "warnings": [], "tasks": [found], "timeblocks": [], "entries": [
        {"type": "scheduled", "taskId": "a", "start": start, "end": end, "allDay": all_day, "isCompleted": False, "isSkipped": False}
        for start, end, all_day in entries or [("2026-11-28T12:00", "2026-11-28T13:00", False)]]}


def ask(folder, found=None, now=NOW, known=KIT, site="YouTube", **more):
    return pause.planned(found or snapshot(), now, known, Path(folder), site, **more)["now"]


def test_only_what_is_planned_for_now_is_offered():
    with tempfile.TemporaryDirectory() as folder:
        assert ask(folder) == [{"id": ID, "title": "Anki", "opens": "Anki", "until": "13:00", "seconds": 45 * 60, "verb": "start"}]
        assert ask(folder, now=NOW + timedelta(minutes=45)) == [] and ask(folder, now=NOW - timedelta(minutes=16)) == []
        assert ask(folder, snapshot(("2026-11-28", "2026-11-29", True))) == []  # a day is not a time
        assert ask(folder, snapshot(archived=True)) == [] and ask(folder, snapshot(complete=False)) == []
        block = {**snapshot(("2026-11-30T12:00", "2026-11-30T13:00", False)), "timeblocks": [
            {"id": "b", "day": "2026-11-28", "path": "Daily/x.md", "title": "Rest", "startTime": "12:00", "endTime": "12:30", "attachments": []}]}
        assert [(r["title"], r["verb"]) for r in ask(folder, block)] == [("Rest", "open")]


def test_the_next_beginning_is_told():
    with tempfile.TemporaryDirectory() as folder:
        two = snapshot(("2026-11-28T12:00", "2026-11-28T13:00", False), ("2026-11-28T14:00", "2026-11-28T15:00", False))
        told = [pause.planned(two, NOW + timedelta(minutes=m), KIT, Path(folder), "YouTube")["next"] for m in (-30, 0, 60, 120)]
        assert told == [15 * 60, 105 * 60, 45 * 60, 0], told
        page = {"french": kits.Kit(("French",), (kits.Step("link", "https://youtube.com/", "youtube.com"),))}
        assert pause.planned(two, NOW, page, Path(folder), "YouTube") == {"now": [], "next": 105 * 60}


def test_a_task_that_opens_the_site_is_not_interrupted():
    page = {"french": kits.Kit(("French",), (kits.Step("link", "https://www.youtube.com/watch?v=x", "youtube.com"),))}
    with tempfile.TemporaryDirectory() as folder:
        assert ask(folder, known=page) == [] and len(ask(folder, known=page, site="Comics")) == 1


def test_a_started_task_is_gone_back_to_and_a_finished_one_is_not_offered():
    with tempfile.TemporaryDirectory() as folder:
        resume.begin(Path(folder), ID, NOW)
        assert ask(folder, session="one")[0]["verb"] == "start"  # it has no workspace to go back to
        resume.set_workspace(Path(folder), ID, "7", "one")
        assert ask(folder, session="one")[0]["verb"] == "back" and ask(folder, session="two")[0]["verb"] == "start"
        resume.finish(Path(folder), NOW, repeats=False)
        assert ask(folder) == []


def test_counts_a_day_off_and_one_question_a_week():
    with tempfile.TemporaryDirectory() as temp:
        folder, day = Path(temp) / "home", NOW.date()
        assert pause.question(folder, day) == 0
        for choice in ("waited", "waited", "started"):
            pause.count(folder, "YouTube", choice, NOW)
        saved = json.loads((folder / "pause.json").read_text())
        assert saved["days"] == {"2026-11-28": {"YouTube": {"waited": 2, "started": 1}}}, saved
        assert stat.S_IMODE((folder / "pause.json").stat().st_mode) == 0o600
        assert pause.question(folder, day) == 3 and pause.question(folder, day + timedelta(days=7)) == 0
        pause.answer(folder, day, "no")
        assert pause.question(folder, day) == pause.question(folder, day + timedelta(days=6)) == 0
        assert len(ask(folder)) == 1
        pause.count(folder, "YouTube", "off", NOW)
        night = NOW.replace(hour=23)
        assert ask(folder) == [] and ask(folder, snapshot(("2026-11-29T01:00", "2026-11-29T02:00", False)), night + timedelta(hours=2, minutes=30)) == []
        assert len(ask(folder, snapshot(("2026-11-29T12:00", "2026-11-29T13:00", False)), NOW + timedelta(days=1))) == 1
        for broken in ("[]", "{", '{"days": 3, "answers": []}'):
            (folder / "pause.json").write_text(broken)
            assert pause.question(folder, day) == 0 and len(ask(folder)) == 1


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()

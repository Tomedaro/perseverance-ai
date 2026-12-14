#!/usr/bin/env python3
"""Change 0010: read-only Today view over the real pinned TaskNotes reader."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ai_system import today
from ai_system.today import Session, Target
from tasknotes_reader_smoke import NOW, digest, empty_vault, task

AS_OF = datetime(2026, 11, 28, 12, 15, tzinfo=timezone.utc)
PRACTICE = """---
tags: [french]
---
# Care conversations
```markdown
# Not a heading inside code
```
## Offering help
Some text.
### Café – l’accueil ?
## Link [[syntax]] cannot be an anchor
"""


def vault_in(temp: str) -> Path:
    return empty_vault(Path(temp) / "My Vault")


def read(vault: Path, state: Path):
    return today.read_today(vault, as_of_epoch=NOW, timezone_name="UTC", state_dir=state)


class Launcher:
    def __init__(self):
        self.uris: list[str] = []

    def __call__(self, uri: str) -> None:
        self.uris.append(uri)


def note(vault: Path, relative: str, text: str) -> Path:
    path = vault / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def pointer_file(state: Path, **fields) -> None:
    data = {"version": 1, "kind": "obsidian_open", "relative_note": "French/Care conversations.md",
            "anchor_kind": "heading", "anchor": "Offering help", "label": "Care conversations",
            "saved_at": "2026-12-14T19:00:00+01:00"} | fields
    state.mkdir(parents=True, exist_ok=True)
    (state / "pointer.json").write_text(json.dumps(data), encoding="utf-8")


def test_empty_day_opens_goals_and_a_remembered_heading():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state" / "today"
        note(vault, "Perseverance/Goals.md", "# Goals\n")
        practice = note(vault, "French/Care conversations.md", PRACTICE)
        view = read(vault, state)
        assert view.state == "empty" and view.rows == () and view.pointer.status == "none", view
        assert today.target_uri(vault, view.goals) == "obsidian://open?vault=My%20Vault&file=Perseverance%2FGoals"

        relative = today.relative_from_picked(vault, practice)
        headings = today.note_headings(today.resolve_note(vault, relative))
        assert relative == "French/Care conversations.md"
        assert headings == ("Care conversations", "Offering help", "Café – l’accueil ?"), headings
        today.save_pointer(state, vault, Target(relative, "Café – l’accueil ?"), now=AS_OF)
        assert stat.S_IMODE(state.stat().st_mode) == 0o700
        assert stat.S_IMODE((state / "pointer.json").stat().st_mode) == 0o600

        again = read(vault, state)
        assert again.state == "empty" and again.pointer.status == "valid", again
        launcher = Launcher()
        Session(vault, again, launcher).open(again.pointer.pointer.target)
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=French%2FCare%20conversations"
                                 "%23Caf%C3%A9%20%E2%80%93%20l%E2%80%99accueil%20%3F"], launcher.uris
        assert today.read_today(vault, as_of_epoch=NOW, timezone_name="UTC",
                                state_dir=Path(temp) / "none").goals == Target("Perseverance/Goals.md")


def test_current_timed_task_opens_its_task_note_deterministically():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "write-letter")
        view = read(vault, state)
        assert view.state == "now", view
        assert [(r.label, r.when, r.target) for r in view.rows] == [
            ("write-letter", "12:00–12:30", Target("Tasks/write-letter.md"))]
        assert read(vault, state) == view
        launcher = Launcher()
        Session(vault, view, launcher).activate()
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=Tasks%2Fwrite-letter"]


def test_overlapping_tasks_ask_and_enter_without_a_selection_opens_nothing():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "one")
        task(vault, "two")
        view = read(vault, state)
        assert view.state == "choose" and [r.label for r in view.rows] == ["one", "two"], view
        launcher = Launcher()
        session = Session(vault, view, launcher)
        assert session.selected is None
        assert session.activate() is None and launcher.uris == []
        session.select(5)
        assert session.activate() is None and launcher.uris == []
        session.select(1)
        session.activate()
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=Tasks%2Ftwo"]


def test_date_level_and_later_tasks_say_today_but_due_only_and_unscheduled_do_not():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "date-level", scheduled="2026-11-28")
        task(vault, "afternoon", scheduled="2026-11-28T15:00:00Z")
        task(vault, "earlier", scheduled="2026-11-28T09:00:00Z")
        task(vault, "tomorrow", scheduled="2026-11-29")
        note(vault, "Tasks/due.md", "---\nmdbase_type: task\nid: due\ntitle: due\nstatus: open\n"
                                    "due: '2026-11-28T18:00:00Z'\n---\n")
        note(vault, "Tasks/someday.md", "---\nmdbase_type: task\nid: someday\ntitle: someday\nstatus: open\n---\n")
        view = read(vault, state)
        assert view.state == "today", view
        assert [(r.label, r.when, r.target.relative_note) for r in view.rows] == [
            ("date-level", "Today", "Tasks/date-level.md"),
            ("afternoon", "15:00–15:30", "Tasks/afternoon.md")], view.rows
        assert Session(vault, view, Launcher()).activate() is None


def test_incomplete_plan_offers_nothing_launchable():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "one")
        (vault / "Tasks/two.md").write_text("---\ntitle: [broken\n---\n", encoding="utf-8")
        for target in (vault, Path(temp) / "missing"):
            view = read(target, state)
            assert view.state == "incomplete" and view.rows == (), view
            launcher = Launcher()
            assert Session(target, view, launcher).activate() is None and launcher.uris == []


def test_broken_pointers_offer_repair_and_forget_removes_them():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        outside = note(Path(temp), "outside/secret.md", "# Secret\n")
        note(vault, "French/Care conversations.md", PRACTICE)
        (vault / "Linked.md").symlink_to(outside)
        cases = {
            "valid": {},
            "note_missing": {"relative_note": "French/Gone.md"},
            "heading_missing": {"anchor": "Renamed section"},
            "invalid": {"relative_note": "../outside/secret.md"},
        }
        for expected, fields in cases.items():
            pointer_file(state, **fields)
            assert today.load_pointer(state, vault).status == expected, (expected, fields)
        for fields in ({"relative_note": "/etc/passwd.md"}, {"relative_note": "French/./x.md"},
                       {"relative_note": "French/\x07.md"}, {"anchor": "a#b"}, {"version": 2},
                       {"anchor_kind": None}, {"saved_at": "yesterday"}):
            pointer_file(state, **fields)
            assert today.load_pointer(state, vault).status == "invalid", fields
        pointer_file(state, relative_note="Linked.md", anchor_kind=None, anchor=None)
        assert today.load_pointer(state, vault).status == "note_missing"
        (state / "pointer.json").write_text("{not json", encoding="utf-8")
        assert today.load_pointer(state, vault).status == "invalid"
        (state / "pointer.json").write_text(" " * 5000, encoding="utf-8")
        assert today.load_pointer(state, vault).status == "invalid"
        for picked in (outside, vault / "Linked.md", vault / "mdbase.yaml", vault / "Missing.md"):
            try:
                today.relative_from_picked(vault, picked)
            except today.NoteRejected:
                continue
            raise AssertionError(picked)
        today.forget_pointer(state)
        assert not (state / "pointer.json").exists()
        assert today.load_pointer(state, vault).status == "none"
        today.forget_pointer(state)


def test_reading_choosing_opening_and_remembering_leave_the_vault_byte_identical():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        note(vault, "Perseverance/Goals.md", "# Goals\n")
        practice = note(vault, "French/Care conversations.md", PRACTICE)
        task(vault, "one")
        before = digest(vault)
        view = read(vault, state)
        relative = today.relative_from_picked(vault, practice)
        today.note_headings(today.resolve_note(vault, relative))
        Session(vault, view, Launcher()).activate()
        today.save_pointer(state, vault, Target(relative, "Offering help"), now=AS_OF)
        Session(vault, read(vault, state), Launcher()).open(Target(relative, "Offering help"))
        today.forget_pointer(state)
        assert digest(vault) == before
        assert sorted(p.name for p in state.iterdir()) == []


def test_no_model_provider_starts():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "one")
        stubs, marker = Path(temp) / "bin", Path(temp) / "provider-called"
        stubs.mkdir()
        for name in ("codex", "claude"):
            stub = stubs / name
            stub.write_text(f"#!/bin/sh\necho {name} >> '{marker}'\n", encoding="utf-8")
            stub.chmod(0o755)
        old_path = os.environ["PATH"]
        os.environ["PATH"] = f"{stubs}:{old_path}"
        try:
            view = read(vault, state)
            Session(vault, view, Launcher()).activate()
        finally:
            os.environ["PATH"] = old_path
        assert view.state == "now", view
        assert not marker.exists()


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Today view)")


if __name__ == "__main__":
    main()

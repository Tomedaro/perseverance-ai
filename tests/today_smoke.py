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
from ai_system.today import DesktopApp, Kit, Session, Step, Target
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


APPS = {"anki.desktop": DesktopApp("anki.desktop", "Anki"),
        "chatgpt.desktop": DesktopApp("chatgpt.desktop", "ChatGPT"),
        "learnharness.desktop": DesktopApp("learnharness.desktop", "LearnHarness"),
        "org.telegram.desktop.desktop": DesktopApp("org.telegram.desktop.desktop", "Telegram")}
ASKED = ("For French speaking, open my Care conversations note at Offering help, Anki, my ChatGPT languages "
         "project https://chatgpt.com/g/g-p-123/project, LearnHarness, and remind me about dictation.")


def step(kind, value, heading=None, via=None, **extra):
    return {"kind": kind, "value": value, "heading": heading, "via": via, **extra}


FRENCH = [step("note", "Care conversations", "Offering help"), step("app", "Anki"),
          step("link", "https://chatgpt.com/g/g-p-123/project", via="ChatGPT"), step("app", "LearnHarness"),
          step("hint", "dictation")]


class FakeDesktop:
    def __init__(self, fail=()):
        self.calls, self.fail = [], set(fail)

    def _do(self, *call):
        self.calls.append(call)
        if call[0] in self.fail or (len(call) > 1 and call[1] in self.fail):
            raise RuntimeError(call[0])

    def enter_empty_workspace(self):
        self._do("enter")
        return "7"

    def handler_for(self, scheme):
        return "md.obsidian.Obsidian.desktop" if scheme == "obsidian" else None

    def bring(self, app_id, workspace):
        self._do("bring", app_id, workspace)

    def open_uri(self, uri, app_id):
        self._do("open", uri, app_id)

    def launch_app(self, app_id):
        self._do("launch", app_id)

    def notify(self, text):
        self._do("notify", text)


def test_installed_apps_lists_visible_entries_first_match_wins():
    with tempfile.TemporaryDirectory() as temp:
        first, second = Path(temp) / "home", Path(temp) / "system"
        entries = {first / "applications/anki.desktop": "Anki", first / "applications/hidden.desktop": None,
                   second / "applications/anki.desktop": "Shadowed", second / "applications/sub/tool.desktop": "Tool",
                   second / "applications/hidden.desktop": "Hidden later"}
        for path, name in entries.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            body = f"Name={name}\n" if name else "Name=Hidden\nNoDisplay=true\n"
            path.write_text(f"[Desktop Entry]\nType=Application\n{body}Exec=x %U\n[Desktop Action new]\nName=No\n",
                            encoding="utf-8")
        apps = today.installed_apps([first, second])
        assert apps == {"anki.desktop": DesktopApp("anki.desktop", "Anki"),
                        "sub-tool.desktop": DesktopApp("sub-tool.desktop", "Tool")}, apps


def test_kit_resolution_accepts_only_what_the_user_typed():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        note(vault, "French/Care conversations.md", PRACTICE)
        kit, problems = today.resolve_kit({"project": "French speaking", "steps": FRENCH},
                                          user_texts=[ASKED], vault=vault, apps=APPS)
        assert problems == [], problems
        assert kit == Kit(("French speaking",), (
            Step("note", "French/Care conversations.md", "Care conversations › Offering help", heading="Offering help"),
            Step("app", "anki.desktop", "Anki"),
            Step("link", "https://chatgpt.com/g/g-p-123/project", "ChatGPT", via="chatgpt.desktop"),
            Step("app", "learnharness.desktop", "LearnHarness"),
            Step("hint", "dictation", "dictation hint"))), kit
        assert kit.opens == "Care conversations › Offering help · Anki · ChatGPT · LearnHarness"
        note(vault, "Old/Care conversations.md", "# Old\n")
        bad = [step("app", "Telegram"), step("link", "http://chatgpt.com/g/g-p-123/project"),
               step("link", "https://evil.example/x"), step("link", "https://chatgpt.com/g/g-p-123/project", via="Zen"),
               step("note", "Care conversations"), step("note", "../outside"), step("hint", "breathing"),
               step("app", "Anki", command="anki --profile other"), {"kind": "shell", "value": "sh"}]
        kit, problems = today.resolve_kit({"project": "French", "steps": bad}, user_texts=[ASKED + " Telegram? no"],
                                          vault=vault, apps={**APPS, "x.desktop": DesktopApp("x.desktop", "Telegram")})
        assert kit is None and len(problems) == len(bad), problems
        many = {"project": "French", "steps": [step("app", "Anki")] * 6}
        kit, problems = today.resolve_kit(many, user_texts=[ASKED], vault=vault, apps=APPS)
        assert len(kit.steps) == 5 and problems == ["start kit: too many steps; extra ignored"]
        for raw in ({"project": "[[French]]", "steps": FRENCH}, {"project": "French", "steps": FRENCH, "x": 1}, []):
            assert today.resolve_kit(raw, user_texts=[ASKED], vault=vault, apps=APPS)[0] is None


def test_kits_are_stored_privately_replaced_by_project_and_dropped_when_tampered():
    with tempfile.TemporaryDirectory() as temp:
        state = Path(temp) / "state"
        french = Kit(("French speaking",), (Step("app", "anki.desktop", "Anki"),))
        today.save_kit(state, french, now=AS_OF)
        today.save_kit(state, Kit(("Housing",), (Step("hint", "dictation", "dictation hint"),)), now=AS_OF)
        assert stat.S_IMODE(state.stat().st_mode) == 0o700
        assert stat.S_IMODE((state / "kits.json").stat().st_mode) == 0o600
        replaced = Kit(("french SPEAKING",), (Step("app", "learnharness.desktop", "LearnHarness"),))
        today.save_kit(state, replaced, now=AS_OF)
        kits = today.load_kits(state)
        assert kits["french speaking"] == replaced and set(kits) == {"french speaking", "housing"}, kits
        data = json.loads((state / "kits.json").read_text(encoding="utf-8"))
        data["kits"][0]["steps"][0] = {"kind": "app", "target": "sh -c rm", "label": "x", "heading": None, "via": None}
        (state / "kits.json").write_text(json.dumps(data), encoding="utf-8")
        assert set(today.load_kits(state)) == {"french speaking"}
        (state / "kits.json").write_text(" " * (today.MAX_KITS_BYTES + 1), encoding="utf-8")
        assert today.load_kits(state) == {}


def test_rows_of_a_project_with_a_kit_offer_start_and_others_do_not():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        task(vault, "Describe your job aloud", scheduled="2026-11-28", extra='projects:\n  - "French speaking"\n')
        task(vault, "Write to the landlord", scheduled="2026-11-28")
        kit = Kit(("French speaking",), (Step("app", "anki.desktop", "Anki"),))
        today.save_kit(state, kit, now=AS_OF)
        view = read(vault, state)
        assert view.state == "today", view
        kits = {row.label: row.kit for row in view.rows}
        assert kits == {"Describe your job aloud": kit, "Write to the landlord": None}, kits
        session = Session(vault, view, Launcher(), desktop=FakeDesktop())
        assert session.activate() is None and session.desktop.calls == []  # nothing selected yet


def test_start_switches_workspace_then_runs_steps_and_retries_only_failures():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        note(vault, "French/Care conversations.md", PRACTICE)
        task(vault, "Describe your job aloud", extra='projects:\n  - "[[French speaking]]"\n')
        kit, _ = today.resolve_kit({"project": "French speaking", "steps": FRENCH}, user_texts=[ASKED],
                                   vault=vault, apps=APPS)
        today.save_kit(state, kit, now=AS_OF)
        before = digest(vault)
        view = read(vault, state)
        assert view.state == "now" and view.rows[0].kit == kit, view
        clock = [100.0]
        desktop = FakeDesktop(fail={"learnharness.desktop"})
        session = Session(vault, view, Launcher(), desktop=desktop, clock=lambda: clock[0])
        result = session.activate()
        assert result.ran and not result.workspace_failed
        assert [s.target for s in result.failed] == ["learnharness.desktop"]
        assert desktop.calls == [
            ("enter",),
            ("bring", "md.obsidian.Obsidian.desktop", "7"),
            ("open", "obsidian://open?vault=My%20Vault&file=French%2FCare%20conversations%23Offering%20help", None),
            ("bring", "anki.desktop", "7"), ("launch", "anki.desktop"),
            ("bring", "chatgpt.desktop", "7"), ("open", "https://chatgpt.com/g/g-p-123/project", "chatgpt.desktop"),
            ("bring", "learnharness.desktop", "7"),
            ("notify", today.HINTS["dictation"])], desktop.calls
        clock[0] += 5
        desktop.calls.clear()
        assert session.start(0).ran is False and desktop.calls == []
        desktop.fail.clear()
        assert session.run_steps(result.failed) == ()
        assert desktop.calls == [("bring", "learnharness.desktop", "7"), ("launch", "learnharness.desktop")]
        clock[0] += 10
        broken = FakeDesktop(fail={"enter"})
        again = Session(vault, view, Launcher(), desktop=broken, clock=lambda: clock[0]).start(0)
        assert again.workspace_failed and again.failed == () and not any(c[0] == "bring" for c in broken.calls)
        assert digest(vault) == before


def test_settle_pulls_late_kit_windows_to_the_task_workspace_only_after_start():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        note(vault, "French/Care conversations.md", PRACTICE)
        kit, _ = today.resolve_kit({"project": "French", "steps": FRENCH}, user_texts=[ASKED], vault=vault, apps=APPS)
        row = today.Row("French", "Today", Target("Tasks/x.md"), "Open task note", kit)
        view = today.TodayView("today", (row,), 0, None, today.PointerState("none"), ())
        desktop = FakeDesktop()
        session = Session(vault, view, Launcher(), desktop=desktop)
        session.settle()
        assert desktop.calls == []  # nothing started, nothing moved
        session.start(0)
        desktop.calls.clear()
        desktop.fail = {"anki.desktop"}  # a refused move must not stop the others
        session.settle()
        assert desktop.calls == [("bring", "md.obsidian.Obsidian.desktop", "7"), ("bring", "anki.desktop", "7"),
                                 ("bring", "chatgpt.desktop", "7"), ("bring", "learnharness.desktop", "7")]


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Today view)")


if __name__ == "__main__":
    main()

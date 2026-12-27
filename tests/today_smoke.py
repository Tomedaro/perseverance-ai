#!/usr/bin/env python3
"""Changes 0010, 0013: Today view selection and Start kits over the real pinned TaskNotes reader."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ai_system import today
from ai_system.declared_intent_cli import build_tasknotes_situation
from ai_system.tasknotes_reader import read_tasknotes_snapshot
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
    snapshot = read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="UTC")
    situation = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC", snapshot=snapshot)
    return today.choose_view(snapshot, situation, as_of_epoch=NOW, timezone_name="UTC",
                             kits=today.load_kits(state))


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


def test_empty_day_and_heading_links():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state" / "today"
        note(vault, "French/Care conversations.md", PRACTICE)
        view = read(vault, state)
        assert view.state == "empty" and view.rows == (), view
        headings = today.note_headings(today.resolve_note(vault, "French/Care conversations.md"))
        assert headings == ("Care conversations", "Offering help", "Café – l’accueil ?"), headings
        launcher = Launcher()
        Session(vault, view, launcher).open(Target("French/Care conversations.md", "Café – l’accueil ?"))
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=French%2FCare%20conversations"
                                 "%23Caf%C3%A9%20%E2%80%93%20l%E2%80%99accueil%20%3F"], launcher.uris
        for bad in ("../outside.md", "/etc/passwd.md", "French/./x.md", "French/\x07.md", "Missing.md"):
            assert today.resolve_note(vault, bad) is None, bad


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


def test_reading_choosing_and_opening_leave_the_vault_byte_identical():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "state"
        note(vault, "French/Care conversations.md", PRACTICE)
        task(vault, "one")
        before = digest(vault)
        view = read(vault, state)
        Session(vault, view, Launcher()).activate()
        Session(vault, view, Launcher()).open(Target("French/Care conversations.md", "Offering help"))
        assert digest(vault) == before
        assert not state.exists()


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
    """`windows`: by application, the workspaces of its open windows, the most recently used first."""

    def __init__(self, fail=(), windows=None, single=(), opens=True):
        self.calls, self.fail, self.single, self.opens = [], set(fail), set(single), opens
        self.open = {app: [today.Window(f"0x{app[:4]}{n}", ws) for n, ws in enumerate(places)]
                     for app, places in (windows or {}).items()}

    def _do(self, *call):
        self.calls.append(call)
        if call[0] in self.fail or (len(call) > 1 and call[1] in self.fail):
            raise RuntimeError(call[0])

    def active_workspace(self):
        return "7"

    def enter_empty_workspace(self):
        self._do("enter")
        return "7"

    def handler_for(self, scheme):
        return {"obsidian": "md.obsidian.Obsidian.desktop", "https": "zen.desktop"}.get(scheme)

    def windows(self, app_id):
        return list(self.open.get(app_id, []))

    def single_window(self, app_id):
        return app_id in self.single

    def go_to(self, workspace):
        self._do("go", workspace)

    def focus(self, address):
        self._do("focus", address)

    def move(self, address, workspace):
        self._do("move", address, workspace)
        self.open = {app: [today.Window(w.address, workspace if w.address == address else w.workspace) for w in found]
                     for app, found in self.open.items()}

    def appear(self, app_id, workspace="1"):
        """A new window, on the workspace Hyprland gives it."""
        found = self.open.setdefault(app_id, [])
        found.insert(0, today.Window(f"0xnew{app_id[:4]}{len(found)}", workspace))

    def open_uri(self, uri, app_id):
        self._do("open", uri, app_id)

    def launch_app(self, app_id):
        self._do("launch", app_id)
        if self.opens:
            self.appear(app_id)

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
        # A window belongs to the application that names its class, else to the one with its name; others are left out.
        named = {"a.desktop": DesktopApp("a.desktop", "Other", "zen-beta"), "zen-beta.desktop": DesktopApp("zen-beta.desktop", "Zen"),
                 "kitty.desktop": DesktopApp("kitty.desktop", "kitty", "special"), "Thunar.desktop": DesktopApp("Thunar.desktop", "Files")}
        assert [a.name for a in today.apps_of_classes(["thunar", "zen-beta", "kitty", "filemanager"], named)] == ["Files", "Zen"]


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
        desktop = FakeDesktop(fail={"learnharness.desktop"}, windows={"md.obsidian.Obsidian.desktop": ["5", "6"],
                                                                      "chatgpt.desktop": ["4"]})
        session = Session(vault, view, Launcher(), desktop=desktop, clock=lambda: clock[0])
        result = session.activate()
        assert result.ran and not result.workspace_failed
        assert [s.target for s in result.failed] == ["learnharness.desktop"]
        assert desktop.calls == [
            ("enter",),
            ("move", "0xmd.o0", "7"), ("move", "0xmd.o1", "7"),
            ("open", "obsidian://open?vault=My%20Vault&file=French%2FCare%20conversations%23Offering%20help", None),
            ("launch", "anki.desktop"),
            ("move", "0xchat0", "7"), ("open", "https://chatgpt.com/g/g-p-123/project", "chatgpt.desktop"),
            ("launch", "learnharness.desktop"),
            ("notify", today.HINTS["dictation"])], desktop.calls
        clock[0] += 5
        desktop.calls.clear()
        assert session.start(0).ran is False and desktop.calls == []
        desktop.fail.clear()
        assert session.run_steps(result.failed) == ()
        assert desktop.calls == [("launch", "learnharness.desktop")]
        clock[0] += 10
        broken = FakeDesktop(fail={"enter"}, windows={"chatgpt.desktop": ["4"]})
        again = Session(vault, view, Launcher(), desktop=broken, clock=lambda: clock[0]).start(0)
        assert again.workspace_failed and again.failed == () and not any(c[0] == "move" for c in broken.calls)
        assert digest(vault) == before


def started(temp, desktop, *steps, sleeps=None):
    view = today.TodayView("today", (today.Row("x", "Today", Target("Tasks/x.md"), "Open task note", Kit(("French",), steps)),), 0, ())
    session = Session(Path(temp), view, Launcher(), desktop=desktop, sleep=(sleeps if sleeps is not None else []).append)
    session.settle()
    assert desktop.calls == []  # nothing started, nothing moved
    assert session.start(0).failed == ()
    return session


def test_settle_pulls_late_windows_to_the_task_once():
    with tempfile.TemporaryDirectory() as temp:
        desktop = FakeDesktop(opens=False)
        session = started(temp, desktop, Step("app", "anki.desktop", "Anki"), Step("app", "learnharness.desktop", "LearnHarness"))
        desktop.calls.clear()
        session.settle()
        assert desktop.calls == []
        desktop.appear("anki.desktop"), desktop.appear("learnharness.desktop")
        desktop.fail = {"0xnewanki0"}  # a refused move must not stop the others, and is tried again
        session.settle()
        assert desktop.calls == [("move", "0xnewanki0", "7"), ("move", "0xnewlear0", "7")], desktop.calls
        desktop.fail, desktop.calls = set(), []
        session.settle()
        desktop.open["anki.desktop"] = [today.Window("0xnewanki0", "2")]  # the user moved it away
        session.settle()
        assert desktop.calls == [("move", "0xnewanki0", "7")], desktop.calls


def test_one_window_is_moved_and_several_stay_where_they_are():
    zen, page = Step("app", "zen.desktop", "Zen"), Step("link", "https://a.example/x", "a.example")
    second = Step("link", "https://b.example", "b.example")
    with tempfile.TemporaryDirectory() as temp:
        one = FakeDesktop(windows={"zen.desktop": ["2"]})
        started(temp, one, zen)
        assert one.calls == [("enter",), ("move", "0xzen.0", "7")], one.calls  # and not started a second time

        several = FakeDesktop(windows={"zen.desktop": ["2", "3"]})
        session = started(temp, several, zen)
        for _ in range(12):
            session.settle()
        assert several.calls == [("enter",), ("launch", "zen.desktop"), ("move", "0xnewzen.2", "7")], several.calls
        assert [w.workspace for w in several.open["zen.desktop"]] == ["7", "2", "3"]

        # It opened no new window: its latest one comes after all.
        stubborn = FakeDesktop(windows={"chatgpt.desktop": ["2", "3"]}, opens=False)
        session = started(temp, stubborn, Step("app", "chatgpt.desktop", "ChatGPT"))
        for _ in range(12):
            session.settle()
        assert stubborn.calls == [("enter",), ("launch", "chatgpt.desktop"), ("move", "0xchat0", "7")], stubborn.calls

        # Anki says it has one main window, so its other windows belong to it.
        anki = FakeDesktop(windows={"anki.desktop": ["2", "3"]}, single={"anki.desktop"})
        started(temp, anki, Step("app", "anki.desktop", "Anki"))
        assert anki.calls == [("enter",), ("move", "0xanki0", "7"), ("move", "0xanki1", "7")], anki.calls

        # Pages go to the task's own browser window, which has to be there first; the browser is not opened twice.
        pages = FakeDesktop(windows={"zen.desktop": ["2", "3"]})
        started(temp, pages, zen, page, second)
        assert pages.calls == [("enter",), ("launch", "zen.desktop"), ("move", "0xnewzen.2", "7"),
                               ("open", "https://a.example/x", None), ("open", "https://b.example", None)], pages.calls
        closed, sleeps = FakeDesktop(), []
        started(temp, closed, page, second, sleeps=sleeps)  # its window never came: the second page opens anyway
        assert closed.calls == [("enter",), ("open", "https://a.example/x", None), ("open", "https://b.example", None)]
        assert round(sum(sleeps)) == today.WINDOW_WAIT_SECONDS


def test_a_chosen_workspace_is_used_as_it_is():
    zen, page = Step("app", "zen.desktop", "Zen"), Step("link", "https://a.example/x", "a.example")

    def calls(windows, *steps, fail=()):
        desktop = FakeDesktop(windows=windows, fail=fail)
        view = today.TodayView("today", (today.Row("x", "Today", Target("x.md"), "", Kit(("French",), steps, workspace=4)),), 0, ())
        result = Session(Path("/"), view, Launcher(), desktop=desktop, sleep=lambda _: None).start(0)
        return desktop.calls, result.workspace_failed

    assert calls({}, zen) == ([("go", "4"), ("launch", "zen.desktop")], False)
    assert calls({"zen.desktop": ["2", "4"]}, zen) == ([("go", "4")], False)  # it is there already: not a second one
    # The page goes to the window on that workspace, also when another one was used last.
    assert calls({"zen.desktop": ["2", "4"]}, page) == (
        [("go", "4"), ("focus", "0xzen.1"), ("open", "https://a.example/x", None)], False)
    assert calls({"zen.desktop": ["4", "2"]}, page) == ([("go", "4"), ("open", "https://a.example/x", None)], False)
    assert calls({}, zen, fail={"go"}) == ([("go", "4"), ("launch", "zen.desktop")], True)
    with tempfile.TemporaryDirectory() as temp:
        state, kit = Path(temp) / "state", Kit(("French",), (zen,), workspace=4)
        today.save_kit(state, kit, now=AS_OF)
        assert today.load_kits(state) == {"french": kit}
        data = json.loads((state / "kits.json").read_text())
        for bad in (11, -1, "4", True, None):
            data["kits"][0]["workspace"] = bad
            (state / "kits.json").write_text(json.dumps(data))
            assert today.load_kits(state) == {}, bad


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Today view)")


if __name__ == "__main__":
    main()

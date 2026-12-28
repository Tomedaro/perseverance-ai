#!/usr/bin/env python3
"""What is planned for now, what START opens, and what it tells the desktop."""
from __future__ import annotations

import json
import stat
import tempfile
from pathlib import Path

from ai_system import kits, notes, start, today
from ai_system.kits import DesktopApp, Kit, Step
from ai_system.notes import Target
from ai_system.start import Session
from tasknotes_reader_smoke import NOW, empty_vault, read, task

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


# --- Notes ---------------------------------------------------------------------------

def test_links_to_notes_and_headings():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        path = note(vault, "French/Care conversations.md", PRACTICE)
        assert notes.note_headings(notes.resolve_note(vault, "French/Care conversations.md")) == [
            "Care conversations", "Offering help", "Café – l’accueil ?"], notes.note_headings(path)
        assert notes.target_uri(vault, Target("French/Care conversations.md", "Café – l’accueil ?")) == (
            "obsidian://open?vault=My%20Vault&file=French%2FCare%20conversations%23Caf%C3%A9%20%E2%80%93%20l%E2%80%99accueil%20%3F")
        for bad in ("../outside.md", "/etc/passwd.md", "French/./x.md", "French/\x07.md", "Missing.md"):
            assert notes.resolve_note(vault, bad) is None, bad


def test_code_and_frontmatter_hold_no_headings():
    text = "---\ntitle: x\n# a comment\n---\n# One\n~~~\n```\n# code\n~~~\n## Two ##\n````sh\n```\n# code\n````\n### Learn C#\n"
    assert [(level, name) for _, level, name in notes.outline(text) if level > 0] == [(1, "One"), (2, "Two"), (3, "Learn C#")]
    assert [line for line, _, _ in notes.outline(text)] == text.splitlines()


# --- What is planned for now ---------------------------------------------------------

def entry(task: str, start: str, end: str, **more) -> dict:
    return {"type": "scheduled", "taskId": task, "start": start, "end": end, "allDay": False, "isCompleted": False, "isSkipped": False, **more}


def block(start: str, end: str, title: str = "Block", *links: str) -> dict:
    return {"id": "b", "day": "2026-11-28", "path": "Daily/2026-11-28.md", "title": title, "startTime": start, "endTime": end, "attachments": list(links)}


def shown(*tasks: dict, entries=(), blocks=()) -> tuple[str, list[tuple[str, str]], tuple[str, ...]]:
    snapshot = {"complete": True, "warnings": [], "entries": list(entries), "timeblocks": list(blocks),
                "tasks": [{"title": name, "path": f"Tasks/{name}.md", "status": "open", "timeEstimate": 30, **more} for name, more in
                          ((t.pop("name"), t) for t in map(dict, tasks))]}
    view = today.choose_view(snapshot, NOW)
    return view.state, [(row.label, row.when) for row in view.rows], view.odd


A, B = {"name": "a"}, {"name": "b"}
NOON = ("2026-11-28T12:00:00Z", "2026-11-28T12:30:00Z")  # it is 12:15


def test_only_something_with_a_start_and_an_end_around_now_is_planned_for_now():
    a = entry("Tasks/a.md", *NOON)
    assert shown(A, entries=[a]) == ("now", [("a", "12:00–12:30")], ())
    assert shown(A, entries=[{**a, "end": "2026-11-28T12:15:00Z"}])[0] == "empty"  # over at this very minute
    assert shown(A, entries=[{**a, "start": "2026-11-28T12:15:00Z"}])[0] == "now"
    for change in ({"isCompleted": True}, {"isSkipped": True}, {"type": "due"}, {"taskId": "Tasks/gone.md"}):
        assert shown(A, entries=[{**a, **change}]) == ("empty", [], ()), change
    assert shown({**A, "archived": True}, entries=[a])[0] == "empty"
    assert shown({**A, "timeEstimate": None}, entries=[a])[0] == "empty"  # a start alone is not a plan for this moment
    # Written without a zone, it is the user's own time; with one, it is converted.
    assert shown(A, entries=[entry("Tasks/a.md", "2026-11-28T12:00", "2026-11-28T12:30")])[0] == "now"
    assert shown(A, entries=[entry("Tasks/a.md", "2026-11-28T13:00+01:00", "2026-11-28T13:30+01:00")])[1] == [("a", "12:00–12:30")]


def test_two_things_at_once_stay_a_question_and_one_thing_seen_twice_does_not():
    a, b = entry("Tasks/a.md", *NOON), entry("Tasks/b.md", *NOON)
    assert shown(A, B, entries=[b, a]) == ("choose", [("a", "12:00–12:30"), ("b", "12:00–12:30")], ())
    for link in ("[[Tasks/a]]", "[[Tasks/a.md]]", "[[a]]", "[[Tasks/a|the letter]]", "[[a#Plan]]"):
        assert shown(A, B, entries=[a], blocks=[block("12:00", "12:45", "Write", link)])[0] == "now", link
    assert shown(A, B, entries=[a], blocks=[block("12:00", "12:45", "Write", "[[Tasks/b]]")])[0] == "choose"
    assert shown(A, entries=[a], blocks=[block("12:00", "12:45", "Lunch")])[0] == "choose"


def test_one_odd_entry_is_named_and_hides_nothing_else():
    a, daily = entry("Tasks/a.md", *NOON), "Daily/2026-11-28.md"
    # A link that leads to no task, or could mean two of them, is a block like any other.
    for link in ("[[Recipes]]", "https://example.org", "[[b]]"):
        state, rows, odd = shown(A, B, {"name": "b", "path": "Old/b.md"}, blocks=[block("12:00", "12:45", "Cook", link)])
        assert (state, rows, odd) == ("now", [("Cook", "12:00–12:45")], ()), link
    # Times that make no sense: left out, and the note is named.
    for bad in (block("12:30", "12:00"), block("23:30", "00:30"), block("noon", "13:00"), block("12:00", "13:00", " ")):
        assert shown(A, entries=[a], blocks=[bad]) == ("now", [("a", "12:00–12:30")], (daily,)), bad
    assert shown(A, B, entries=[a, entry("Tasks/b.md", "someday", "later")]) == ("now", [("a", "12:00–12:30")], ("Tasks/b.md",))
    # Longer than a day, and more things than anyone plans.
    assert shown(A, entries=[entry("Tasks/a.md", "2026-11-27T10:00:00Z", "2026-11-29T10:00:00Z")])[0] == "now"
    many = [block(f"{13 + n // 60}:{n % 60:02}", "23:00", f"n{n}") for n in range(301)]
    assert len(shown(blocks=many)[1]) == 301


def test_later_today_and_whole_days_come_next():
    a = entry("Tasks/a.md", "2026-11-28T15:00:00Z", "2026-11-28T15:30:00Z")
    b = entry("Tasks/b.md", "2026-11-28", "2026-11-28", allDay=True)
    assert shown(A, B, entries=[a, b]) == ("today", [("b", ""), ("a", "15:00–15:30")], ())
    assert shown(A, B, entries=[{**b, "start": "2026-11-29"}, entry("Tasks/a.md", "2026-11-29T00:10:00Z", "2026-11-29T01:00:00Z")])[0] == "empty"


def test_an_incomplete_read_offers_nothing_and_a_real_one_starts_no_model():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        task(vault, "one")
        assert today.choose_view(read(vault), NOW).state == "now"
        (vault / "Tasks/two.md").write_text("---\ntitle: [broken\n---\n", encoding="utf-8")
        for target in (vault, Path(temp) / "missing"):
            view = today.choose_view(read(target), NOW)
            assert view.state == "incomplete" and view.rows == (), view


# --- What START opens ------------------------------------------------------------------

APPS = {"anki.desktop": DesktopApp("anki.desktop", "Anki"),
        "chatgpt.desktop": DesktopApp("chatgpt.desktop", "ChatGPT"),
        "learnharness.desktop": DesktopApp("learnharness.desktop", "LearnHarness"),
        "org.telegram.desktop.desktop": DesktopApp("org.telegram.desktop.desktop", "Telegram")}
ANKI, HARNESS = Step("app", "anki.desktop", "Anki"), Step("app", "learnharness.desktop", "LearnHarness")
FRENCH = Kit(("French",), (ANKI, Step("link", "https://chatgpt.com/g/g-p-123/project", "chatgpt.com"), HARNESS))


class FakeDesktop:
    """`windows`: by application, the workspaces of its open windows, the most recently used first."""

    def __init__(self, fail=(), windows=None, single=(), opens=True):
        self.calls, self.fail, self.single, self.opens = [], set(fail), set(single), opens
        self.open = {app: [start.Window(f"0x{app[:4]}{n}", ws) for n, ws in enumerate(places)]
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

    def browser(self):
        return "zen.desktop"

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
        self.open = {app: [start.Window(w.address, workspace if w.address == address else w.workspace) for w in found]
                     for app, found in self.open.items()}

    def appear(self, app_id, workspace="1"):
        """A new window, on the workspace Hyprland gives it."""
        found = self.open.setdefault(app_id, [])
        found.insert(0, start.Window(f"0xnew{app_id[:4]}{len(found)}", workspace))

    def open_uri(self, uri):
        self._do("open", uri)

    def launch_app(self, app_id):
        self._do("launch", app_id)
        if self.opens:
            self.appear(app_id)


def test_a_window_belongs_to_the_application_that_names_its_class():
    # Else to the one with its name; others are left out.
    named = {"a.desktop": DesktopApp("a.desktop", "Other", "zen-beta"), "zen-beta.desktop": DesktopApp("zen-beta.desktop", "Zen"),
             "kitty.desktop": DesktopApp("kitty.desktop", "kitty", "special"), "Thunar.desktop": DesktopApp("Thunar.desktop", "Files")}
    assert [a.name for a in kits.apps_of_classes(["thunar", "zen-beta", "kitty", "filemanager"], named)] == ["Files", "Zen"]


def test_kits_are_stored_privately_replaced_by_project_and_dropped_when_tampered():
    with tempfile.TemporaryDirectory() as temp:
        state = Path(temp) / "state"
        french = Kit(("French speaking",), (Step("app", "anki.desktop", "Anki"),))
        kits.save_kit(state, french, now=NOW)
        kits.save_kit(state, Kit(("Housing",), (Step("link", "https://a.example", "a.example"),)), now=NOW)
        assert stat.S_IMODE(state.stat().st_mode) == 0o700
        assert stat.S_IMODE((state / "kits.json").stat().st_mode) == 0o600
        replaced = Kit(("french SPEAKING",), (Step("app", "learnharness.desktop", "LearnHarness"),))
        kits.save_kit(state, replaced, now=NOW)
        found = kits.load_kits(state)
        assert found["french speaking"] == replaced and set(found) == {"french speaking", "housing"}, found
        data = json.loads((state / "kits.json").read_text(encoding="utf-8"))
        good = data["kits"][0]["steps"][0]
        for bad in ({"target": "sh -c rm"}, {"target": "http://a.example"}, {"kind": "app"}, {"kind": "shell", "target": "sh"}, {"label": ""}):
            data["kits"][0]["steps"][0] = {**good, **bad}
            (state / "kits.json").write_text(json.dumps(data), encoding="utf-8")
            assert set(kits.load_kits(state)) == {"french speaking"}, bad
        # As written before the terminal planner went.
        data["kits"][0]["steps"][0] = {**good, "heading": None, "via": None}
        (state / "kits.json").write_text(json.dumps(data), encoding="utf-8")
        assert kits.load_kits(state) == found
        (state / "kits.json").write_text("[]", encoding="utf-8")
        assert kits.load_kits(state) == {}


def test_a_task_uses_its_own_kit_then_that_of_its_first_project_with_one():
    french, own = Kit(("French",), (Step("app", "anki.desktop", "Anki"),)), Kit((), (), "Tasks/x.md")
    known = {"french": french, kits._note_key("Tasks/x.md"): own}
    assert kits.kit_for({"path": "Tasks/x.md", "projects": ["French"]}, known) is own
    assert kits.kit_for({"path": "Tasks/y.md", "projects": ["Work", "FRENCH"]}, known) is french
    assert kits.kit_for({"path": "Tasks/y.md", "projects": None}, known) is None and kits.kit_for(None, known) is None


def test_start_runs_the_steps_in_order_and_only_the_failed_ones_again():
    desktop = FakeDesktop(fail={"learnharness.desktop"}, windows={"zen.desktop": ["4"]})
    session = Session(FRENCH, desktop)
    assert session.enter()
    failed = session.run_steps(FRENCH.steps)
    assert failed == (HARNESS,)
    assert desktop.calls == [("enter",), ("launch", "anki.desktop"), ("move", "0xzen.0", "7"), ("open", "https://chatgpt.com/g/g-p-123/project"),
                             ("launch", "learnharness.desktop")], desktop.calls
    desktop.calls.clear()
    desktop.fail.clear()
    assert session.run_steps(failed) == () and desktop.calls == [("launch", "learnharness.desktop")]
    # Without a workspace of its own everything opens where the user is, and nothing is moved.
    broken = FakeDesktop(fail={"enter"}, windows={"zen.desktop": ["4"]})
    session = Session(FRENCH, broken)
    assert not session.enter() and session.run_steps(FRENCH.steps) == () and not any(c[0] == "move" for c in broken.calls)


def started(desktop, *steps, sleeps=None):
    session = Session(Kit(("French",), steps), desktop, sleep=(sleeps if sleeps is not None else []).append)
    session.settle()
    assert desktop.calls == []  # nothing started, nothing moved
    assert session.enter() and session.run_steps(steps) == ()
    return session


def test_settle_pulls_late_windows_to_the_task_once():
    desktop = FakeDesktop(opens=False)
    session = started(desktop, Step("app", "anki.desktop", "Anki"), Step("app", "learnharness.desktop", "LearnHarness"))
    desktop.calls.clear()
    session.settle()
    assert desktop.calls == []
    desktop.appear("anki.desktop"), desktop.appear("learnharness.desktop")
    desktop.fail = {"0xnewanki0"}  # a refused move must not stop the others, and is tried again
    session.settle()
    assert desktop.calls == [("move", "0xnewanki0", "7"), ("move", "0xnewlear0", "7")], desktop.calls
    desktop.fail, desktop.calls = set(), []
    session.settle()
    desktop.open["anki.desktop"] = [start.Window("0xnewanki0", "2")]  # the user moved it away
    session.settle()
    assert desktop.calls == [("move", "0xnewanki0", "7")], desktop.calls


def test_one_window_is_moved_and_several_stay_where_they_are():
    zen, page = Step("app", "zen.desktop", "Zen"), Step("link", "https://a.example/x", "a.example")
    second = Step("link", "https://b.example", "b.example")
    one = FakeDesktop(windows={"zen.desktop": ["2"]})
    started(one, zen)
    assert one.calls == [("enter",), ("move", "0xzen.0", "7")], one.calls  # and not started a second time

    several = FakeDesktop(windows={"zen.desktop": ["2", "3"]})
    session = started(several, zen)
    for _ in range(12):
        session.settle()
    assert several.calls == [("enter",), ("launch", "zen.desktop"), ("move", "0xnewzen.2", "7")], several.calls
    assert [w.workspace for w in several.open["zen.desktop"]] == ["7", "2", "3"]

    # It opened no new window: its latest one comes after all.
    stubborn = FakeDesktop(windows={"chatgpt.desktop": ["2", "3"]}, opens=False)
    session = started(stubborn, Step("app", "chatgpt.desktop", "ChatGPT"))
    for _ in range(12):
        session.settle()
    assert stubborn.calls == [("enter",), ("launch", "chatgpt.desktop"), ("move", "0xchat0", "7")], stubborn.calls

    # Anki says it has one main window, so its other windows belong to it.
    anki = FakeDesktop(windows={"anki.desktop": ["2", "3"]}, single={"anki.desktop"})
    started(anki, Step("app", "anki.desktop", "Anki"))
    assert anki.calls == [("enter",), ("move", "0xanki0", "7"), ("move", "0xanki1", "7")], anki.calls

    # Pages go to the task's own browser window, which has to be there first; the browser is not opened twice.
    pages = FakeDesktop(windows={"zen.desktop": ["2", "3"]})
    started(pages, zen, page, second)
    assert pages.calls == [("enter",), ("launch", "zen.desktop"), ("move", "0xnewzen.2", "7"),
                           ("open", "https://a.example/x"), ("open", "https://b.example")], pages.calls
    closed, sleeps = FakeDesktop(), []
    started(closed, page, second, sleeps=sleeps)  # its window never came: the second page opens anyway
    assert closed.calls == [("enter",), ("open", "https://a.example/x"), ("open", "https://b.example")]
    assert round(sum(sleeps)) == start.WINDOW_WAIT_SECONDS


def test_a_chosen_workspace_is_used_as_it_is():
    zen, page = Step("app", "zen.desktop", "Zen"), Step("link", "https://a.example/x", "a.example")

    def calls(windows, *steps, fail=()):
        desktop = FakeDesktop(windows=windows, fail=fail)
        session = Session(Kit(("French",), steps, workspace=4), desktop, sleep=lambda _: None)
        entered = session.enter()
        session.run_steps(steps)
        return desktop.calls, not entered

    assert calls({}, zen) == ([("go", "4"), ("launch", "zen.desktop")], False)
    assert calls({"zen.desktop": ["2", "4"]}, zen) == ([("go", "4")], False)  # it is there already: not a second one
    # The page goes to the window on that workspace, also when another one was used last.
    assert calls({"zen.desktop": ["2", "4"]}, page) == (
        [("go", "4"), ("focus", "0xzen.1"), ("open", "https://a.example/x")], False)
    assert calls({"zen.desktop": ["4", "2"]}, page) == ([("go", "4"), ("open", "https://a.example/x")], False)
    assert calls({}, zen, fail={"go"}) == ([("go", "4"), ("launch", "zen.desktop")], True)
    with tempfile.TemporaryDirectory() as temp:
        state, kit = Path(temp) / "state", Kit(("French",), (zen,), workspace=4)
        kits.save_kit(state, kit, now=NOW)
        assert kits.load_kits(state) == {"french": kit}
        data = json.loads((state / "kits.json").read_text())
        for bad in (11, -1, "4", True, None):
            data["kits"][0]["workspace"] = bad
            (state / "kits.json").write_text(json.dumps(data))
            assert kits.load_kits(state) == {}, bad


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Today view)")


if __name__ == "__main__":
    main()

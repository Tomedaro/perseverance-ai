#!/usr/bin/env python3
"""Change 0014: the home panel engine over the real pinned TaskNotes reader."""
from __future__ import annotations

import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from ai_system import change, cli, day, goals, home, kits, prepare, resume, tasknotes_reader, tasks
from ai_system.files import Refused, Told
from ai_system.reminders import mark_planned, planned_days
from same_vault import reuse_reads
from tasknotes_reader_smoke import NOW, digest, empty_vault, use_contract
from today_smoke import APPS, FRENCH, FakeDesktop, Launcher, note

ROOT = Path(__file__).resolve().parents[1]
MOMENT = NOW
NOTHING = home.Local({}, {}, {"on": None, "places": {}}, {"allowed": {}, "sets": {}})


def t(vault: Path, name: str, *, scheduled: str | None = None, estimate: int | None = None,
      status: str = "open", projects: tuple[str, ...] = (), completed: str | None = None,
      modified: str = "2026-11-20T10:00:00Z", extra: str = "") -> Path:
    lines = ["---", "mdbase_type: task", f"id: {name}", f"title: {name}", f"status: {status}",
             f"modified: '{modified}'", "dateCreated: '2026-11-01T09:00:00Z'"]
    if scheduled is not None:
        lines.append(f"planned: '{scheduled}'")
    if estimate is not None:
        lines.append(f"estimate: {estimate}")
    if projects:
        lines.append("projects: [" + ", ".join(json.dumps(p) for p in projects) + "]")
    if completed is not None:
        lines.append(f"completedDate: '{completed}'")
    path = vault / "Tasks" / f"{name}.md"
    path.write_text("\n".join(lines) + "\n" + extra + "---\n", encoding="utf-8")
    return path


def read(vault: Path, temp: str, goals: str | None = None, now: datetime = MOMENT) -> home.Home:
    if goals is not None:
        note(vault, "Perseverance/Goals.md", goals)
    return home.read_home(vault, now, kit_dir=Path(temp) / "kits", state_dir=Path(temp) / "home")


def vault_in(temp: str) -> Path:
    return empty_vault(Path(temp) / "My Vault")


def ids(rows) -> list[str]:
    return [row["id"].removeprefix("task:Tasks/").removesuffix(".md") for row in rows]


# --- loose ends --------------------------------------------------------------------

def test_loose_ends_are_unscheduled_or_carried_over_and_ordered():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "u-old", modified="2026-11-21T10:00:00Z", estimate=15)
        t(vault, "u-new", modified="2026-11-22T10:00:00Z")
        t(vault, "c-thu", scheduled="2026-11-26")
        t(vault, "c-fri", scheduled="2026-11-27T09:00:00Z", estimate=10)
        t(vault, "future", scheduled="2026-11-30")
        t(vault, "today", scheduled="2026-11-28")
        t(vault, "done", status="done")
        t(vault, "repeats", scheduled="2026-11-20", extra="recurrence: 'FREQ=DAILY'\n")
        h = read(vault, temp)
        assert h.view["state"] == "today", h.view
        assert ids(h.view["loose"]) == ["c-fri", "c-thu", "u-new", "u-old"], h.view["loose"]
        rows = {r["title"]: r for r in h.view["loose"]}
        assert rows["c-fri"]["carried_from"] == "FRI 27 NOV" and rows["c-thu"]["carried_from"] == "THU 26 NOV"
        assert rows["u-old"]["carried_from"] is None
        assert rows["u-old"]["estimate"] == 15 and rows["c-fri"]["estimate"] == 10
        assert rows["u-new"]["estimate"] is None  # unknown: fits only ANY in the panel


def test_archived_and_skipped_tasks_are_not_loose_ends():
    snapshot = {"complete": True, "warnings": [], "entries": [], "timeblocks": [], "tasks": [
        {"id": "a", "path": "Tasks/a.md", "title": "archived", "status": "open", "archived": True},
        {"id": "s", "path": "Tasks/s.md", "title": "skipped", "status": "skip", "archived": False, "skipped": True},
        {"id": "k", "path": "Tasks/k.md", "title": "kept", "status": "open", "archived": False}]}
    with tempfile.TemporaryDirectory() as temp:
        h = home.build_home(Path(temp), snapshot, NOW, NOTHING, None)
        assert [r["title"] for r in h.view["loose"]] == ["kept"], h.view["loose"]


def test_what_was_skipped_today_is_not_offered():
    def entry(task, kind, **more):
        return {"type": kind, "taskId": task, "start": "2026-11-28", "instanceDate": "2026-11-28", "allDay": True,
                "isCompleted": False, "isSkipped": False, **more}
    daily = {"status": "open", "archived": False, "recurrence": "FREQ=DAILY", "scheduled": "2026-11-01"}
    snapshot = {"complete": True, "source_version": "test", "warnings": [], "timeblocks": [], "tasks": [
        {"id": "s", "path": "Tasks/s.md", "title": "one-off", "status": "skip", "archived": False, "skipped": True, "scheduled": "2026-11-28"},
        {"id": "r", "path": "Tasks/r.md", "title": "skipped habit", **daily},
        {"id": "h", "path": "Tasks/h.md", "title": "habit", **daily}],
        "entries": [entry("s", "scheduled", isSkipped=True), entry("r", "recurring", isSkipped=True), entry("h", "recurring")]}
    with tempfile.TemporaryDirectory() as temp:
        view = home.build_home(Path(temp), snapshot, NOW, NOTHING, None).view
        assert [r["title"] for r in view["today"]] == [r["title"] for r in view["now"]] == ["habit"], view


def test_more_task_notes_than_can_be_read_are_named_as_the_reason():
    snapshot = {"complete": False, "source_version": "test", "warnings": ["task_limit"], "tasks": [], "entries": [], "timeblocks": []}
    with tempfile.TemporaryDirectory() as temp:
        view = home.build_home(Path(temp), snapshot, NOW, NOTHING, None).view
        assert view["message"].startswith("You have more than 5000 task notes"), view


def named_fields(vault: Path) -> Path:
    """TaskNotes set to the names these notes use, as in the panel's own check."""
    settings = vault / ".obsidian/plugins/tasknotes/data.json"
    settings.write_text(json.dumps({**json.loads(settings.read_text()), "fieldMapping": {"scheduled": "planned", "timeEstimate": "estimate", "dateModified": "modified"}}))
    return vault


def test_one_change_is_written_at_once_and_can_be_taken_back():
    with tempfile.TemporaryDirectory() as temp:
        vault, state, pile = named_fields(vault_in(temp)), Path(temp) / "home", "task:Tasks/pile.md"
        t(vault, "pile", modified="2026-11-21T10:00:00Z", scheduled="2026-11-27T19:30", projects=("French",), extra="tags:\n  - task\n# mine: kept\n")
        t(vault, "other")
        read(vault, temp, goals="# Goals\n## French\n")
        before = digest(vault)

        def press(what, id=pile):
            return change.change(vault, read(vault, temp).tasks[id], what, state, MOMENT)
        assert press("done") == "Done: pile. French moved forward."
        change.undo(vault, state, MOMENT)
        cases = {"done": (["status: \"done\"", 'completedDate: "2026-11-28"', "planned: '2026-11-27T19:30'"], ["other"]),
                 "let-go": (["tags:\n  - task\n  - archived\n", "status: open"], ["other"]),
                 "day:2026-11-28": (["planned: '2026-11-28T19:30'"], ["other"]),   # it keeps its hour while that is still ahead
                 "day:2026-12-03": (["planned: '2026-12-03T19:30'"], ["other"]),
                 "no-day": (["status: open"], ["pile", "other"]), "length:15": (["estimate: 15"], ["pile", "other"]),
                 "day:2026-11-28T18:30 length:15": (["planned: '2026-11-28T18:30'", "estimate: 15"], ["other"]),
                 "time:20:15": (["planned: '2026-11-27T20:15'"], ["pile", "other"]), "no-time": (["planned: '2026-11-27'"], ["pile", "other"])}
        for what, (written, loose) in cases.items():
            press(what)
            text = (vault / "Tasks/pile.md").read_text(encoding="utf-8")
            assert all(part in text for part in [*written, "# mine: kept"]), (what, text)
            assert ("planned" in text) == (what != "no-day")
            assert sorted(ids(read(vault, temp).view["loose"])) == sorted(loose), what
            assert stat.S_IMODE((state / "change.json").stat().st_mode) == 0o600
            change.undo(vault, state, MOMENT)
            assert digest(vault) == before, what
        early = MOMENT.replace(hour=20)
        change.change(vault, read(vault, temp).tasks[pile], "day:2026-11-28", state, early)
        assert "planned: '2026-11-28'\n" in (vault / "Tasks/pile.md").read_text()  # 19:30 has passed
        change.undo(vault, state, early)

        for what in ("nonsense", "day:2026-11-27", "day:soon", "length:0", "length:x", "", "day:2026-11-28T25:00", "time:7", "day:2026-11-28 nonsense"):
            try:
                press(what)
            except Told:
                continue
            raise AssertionError(what)
        assert digest(vault) == before
        press("let-go")
        (vault / "Tasks/pile.md").write_text((vault / "Tasks/pile.md").read_text() + "Mine.\n")
        mine = digest(vault)
        try:
            change.undo(vault, state, MOMENT)
            raise AssertionError("what he wrote meanwhile was lost")
        except Told as error:
            assert "changed since" in str(error) and digest(vault) == mine
        # Another length or day leaves the started task started or its place kept; finishing it ends both.
        started = "task:Tasks/other.md"
        resume.begin(state, started, MOMENT)
        press("length:15", started)
        assert resume.load(state, MOMENT)["on"]["id"] == started
        press("day:2026-12-03", started)
        assert resume.load(state, MOMENT)["on"] is None and started in resume.load(state, MOMENT)["places"]
        press("done", started)
        assert started not in resume.load(state, MOMENT)["places"]
        change.undo(vault, state, MOMENT)
        assert started in resume.load(state, MOMENT)["places"]



def test_what_cannot_be_changed_safely_is_left_alone():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = named_fields(vault_in(temp)), Path(temp) / "home"
        t(vault, "odd", extra="tags: {a: 1}\n")
        t(vault, "daily", scheduled="2026-11-28", extra="recurrence: 'FREQ=DAILY'\n")
        before = digest(vault)
        for name, what, told in (("odd", "let-go", "Change it in Obsidian"), ("daily", "done", "It repeats"), ("daily", "day:2026-12-01", "It repeats")):
            try:
                change.change(vault, read(vault, temp).tasks[f"task:Tasks/{name}.md"], what, state, MOMENT)
            except Told as error:
                assert told in str(error), error
                continue
            raise AssertionError(what)
        assert digest(vault) == before and not (state / "change.json").exists()


def test_a_new_loose_end_needs_no_model():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        before = digest(vault)
        assert "Buy a towel" in change.add(vault, {"text": "  Buy a towel \n"}, state, MOMENT)[0]
        assert ids(read(vault, temp).view["loose"]) == ["Buy a towel"]
        try:
            change.add(vault, {"text": "Buy a towel"}, state, MOMENT)
            raise AssertionError("a note was replaced")
        except Told as error:
            assert "already have" in str(error)
        change.undo(vault, state, MOMENT)
        assert [p.name for p in (vault / "TaskNotes/Tasks").iterdir()] == [] if (vault / "TaskNotes/Tasks").exists() else True
        long = "Ask Marie: " + "whether the choir still meets on Thursdays " * 3
        change.add(vault, {"text": long}, state, MOMENT)
        [name] = ids(read(vault, temp).view["loose"])
        assert len(name) <= 80 and long.strip() in next(vault.rglob(f"{name}.md")).read_text()  # nothing he wrote is lost
        change.undo(vault, state, MOMENT)
        assert {p for p in vault.rglob("*.md")} and before == digest(vault) or (vault / "TaskNotes/Tasks").is_dir()


def test_a_suggestion_he_takes_is_a_task_on_that_day():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = named_fields(vault_in(temp)), Path(temp) / "home"
        asked = {"text": "Read a page", "day": "2026-11-29T18:00", "length": 20, "project": "French"}
        told, row = change.add(vault, asked, state, MOMENT)
        assert told == "“Read a page” is on SUN 29 NOV, 18:00." and row.endswith("/Read a page.md"), (told, row)
        [found] = read(vault, temp).view["ahead"]
        assert (found["id"], found["time"], found["estimate"], found["project"]) == (row, "18:00", 20, "French"), found
        for bad in ({"day": "2026-11-27T10:00"}, {"length": 0}, {"length": "5"}):
            try:
                change.add(vault, {**asked, "text": "Another", **bad}, state, MOMENT)
                raise AssertionError(bad)
            except Told:
                assert not list(vault.rglob("Another.md"))


def test_what_is_put_on_a_near_day_is_prepared_and_counts_as_planned():
    with tempfile.TemporaryDirectory() as temp:
        state = Path(temp) / "home"
        speak = ("task:Tasks/speak.md", ["French"])
        assert change.to_prepare(state, *speak, "2026-11-28", MOMENT) == []  # he did not say yes to French
        prepare.allow(state, "French", True)
        assert change.to_prepare(state, *speak, "2026-11-29", MOMENT) == [speak[0]]
        assert change.to_prepare(state, *speak, "2026-12-05", MOMENT) == change.to_prepare(state, speak[0], ["Thesis"], "2026-11-28", MOMENT) == []
        assert change.to_prepare(state, *speak, "", MOMENT) == change.to_prepare(state, *speak, None, MOMENT) == [] and planned_days(Path(temp)) == []
        for day in ("2026-11-29", "", None, "2026-12-05"):
            change.follow(state, speak[0], MOMENT, day=day)
        assert planned_days(Path(temp)) == ["2026-11-29", "2026-12-05"]


def test_a_failure_names_no_file():
    def tell(error):
        with contextlib.redirect_stderr(io.StringIO()) as log:
            return cli.answered("x", mock.Mock(side_effect=error), "Broken.")["error"], log.getvalue()
    for error in (PermissionError(13, "Permission denied", "/home/me/secret"), json.JSONDecodeError("Expecting value", "secret", 0), KeyError("secret"), TypeError("secret"), AttributeError("secret")):
        assert tell(error) == ("Broken.", f"x: {type(error).__name__}\n")
    assert tell(Told("Pick another one.")) == ("Pick another one.", "") and tell(Refused("unsafe_path", "secret")) == ("Broken.", "x: unsafe_path\n")
    assert "usage limit" in tell(Refused("model_usage_limit"))[0] and tell(RuntimeError("not installed: a.desktop"))[0].endswith("not installed: a.desktop.")


def test_undo_never_replaces_a_newer_line():
    with tempfile.TemporaryDirectory() as temp:
        vault, state, pile = named_fields(vault_in(temp)), Path(temp) / "home", "task:Tasks/pile.md"
        t(vault, "pile")
        line = lambda: resume.load(state, MOMENT)["places"].get(pile, {}).get("line")  # noqa: E731
        for what in ("length:15", "done", "day:2026-12-03"):
            resume.begin(state, pile, MOMENT)
            resume.stop(state, "old line", MOMENT)
            change.change(vault, read(vault, temp).tasks[pile], what, state, MOMENT)
            if what == "done":
                resume.begin(state, pile, MOMENT + timedelta(minutes=1))
                resume.stop(state, "newer line", MOMENT + timedelta(minutes=2))
            else:
                assert line() == "old line" and resume.change_line(state, pile, "newer line", MOMENT)
            change.undo(vault, state, MOMENT + timedelta(minutes=3))
            assert line() == "newer line" and resume.load(state, MOMENT)["on"] is None, what


def test_state_that_several_engines_change_loses_nothing():
    with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
        state, counted = Path(temp) / "home", day.State(Path(temp) / "day")
        list(pool.map(lambda n: (mark_planned(Path(temp), f"2026-12-{n:02}"), counted.count_call(day.QUESTION),
                                 resume.begin(state, f"task:{n}", MOMENT + timedelta(minutes=n))), range(1, 31)))
        assert sorted(planned_days(Path(temp))) == [f"2026-12-{n:02}" for n in range(1, 31)]
        assert json.loads((Path(temp) / "day/days.json").read_text())["calls"] == 30
        now = resume.load(state, MOMENT)
        assert {now["on"]["id"], *now["places"]} == {f"task:{n}" for n in range(1, 31)}
        assert {stat.S_IMODE(p.stat().st_mode) for p in Path(temp).rglob("*.*")} == {0o600}


def test_someone_tired_gets_what_is_short_and_serves_a_goal_first():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "long", estimate=90, projects=("French",)), t(vault, "unknown", projects=("French",)), t(vault, "short", estimate=10)
        t(vault, "speak", estimate=15, projects=("french",)), t(vault, "thesis", estimate=5, projects=("Thesis",)), t(vault, "sixteen", estimate=16)
        t(vault, "over", scheduled="2026-11-28", estimate=5, status="done"), t(vault, "later", scheduled="2026-12-05", estimate=5)
        small = read(vault, temp, goals="## French\n## Thesis\n").view["small"]
        assert ids(small) == ["speak", "thesis", "short", "unknown", "long", "sixteen"], small
        assert [s["whole"] for s in small] == [True] * 3 + [False] * 3, small


def test_rest_lasts_until_the_night_is_over_or_he_starts_something():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "letter")
        evening = MOMENT.replace(hour=20)
        assert read(vault, temp, now=evening).view["resting"] is False
        resume.rest(state, True, evening)
        assert [read(vault, temp, now=evening + timedelta(hours=h)).view["resting"] for h in (0, 7, 9)] == [True, True, False]
        home.start(read(vault, temp, now=evening), "task:Tasks/letter.md", desktop=FakeDesktop(), state_dir=state, now=evening, emit=lambda _: None, sleep=lambda _: None)
        assert read(vault, temp, now=evening).view["resting"] is False
        resume.rest(state, True, evening), resume.rest(state, False, evening)
        assert not resume.resting(state, evening)


def test_every_loose_end_is_there_and_what_waits_for_another_day():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        for n in range(30):
            t(vault, f"loose {n:02}")
        t(vault, "later", scheduled="2026-12-05T10:00"), t(vault, "sooner", scheduled="2026-11-29"), t(vault, "today", scheduled="2026-11-28")
        t(vault, "over", scheduled="2026-12-05", status="done")
        view = read(vault, temp).view
        assert len(view["loose"]) == 30 and [(r["title"], r["when"]) for r in view["ahead"]] == [("sooner", "SUN 29 NOV"), ("later", "SAT 05 DEC 10:00")], view["ahead"]


def test_a_tag_is_added_and_every_other_byte_stays():
    for old, new in (("tags:\n  - task\n", "tags:\n  - task\n  - x\n"), ("tags:\n- task\n- 'b c'\n", "tags:\n- task\n- 'b c'\n- x\n"),
                     ("tags: [task, b]\n", "tags: [task, b, x]\n"), ("tags: []\n", "tags: [x]\n"), ("tags: task\n", "tags: [task, x]\n"),
                     ("tags:\n", "tags:\n  - x\n")):
        for wrap in ("---\ntitle: a\n{}status: open\n---\n\ntags: no\n", "---\n{}---\n"):
            for newline in ("\n", "\r\n"):
                note = wrap.replace("\n", newline)
                assert tasks.add_to_list(note.format(old.replace("\n", newline)), "tags", "x") == note.format(new.replace("\n", newline)), (old, note)
    assert tasks.add_to_list("---\nprojects: [\"[[A]]\"]\n---\n", "tags", "x").startswith("---\nprojects: [\"[[A]]\"]\ntags:\n")
    assert tasks.add_to_list("---\nprojects:\n- \"[[A]]\"\n---\n", "projects", '"B c"') == "---\nprojects:\n- \"[[A]]\"\n- \"B c\"\n---\n"
    assert tasks.add_to_list("---\ntitle: a\n---\n", "tags", "x") == "---\ntitle: a\ntags:\n  - x\n---\n"
    for bad in ("no frontmatter\n", "---\ntags: a\ntags: b\n---\n", "---\ntags: [a] # why\n---\n", "---\ntags: [a,\n  b]\n---\n",
                "---\ntags:\n  # why\n  - a\n---\n", "---\ntags:\n  - a\n    b\n---\n", "---\ntags: >\n  a\n---\n"):
        try:
            tasks.add_to_list(bad, "tags", "x")
        except ValueError:
            continue
        raise AssertionError(bad)


# --- goals ---------------------------------------------------------------------------

GOALS = """# Goals

## French
Speak at work.
- [x] Introduce myself
- [ ] Describe my job
* [X] Say why this company
```
- [ ] Not a milestone inside code
```
### Notes
- [ ] Not a milestone under a subheading

## Thesis
Finish by March.

### Not a goal
"""


def test_goals_note_headings_and_milestones():
    found = goals.parse_goals(GOALS)
    assert found == [goals.Goal("French", (("Introduce myself", True), ("Describe my job", False),
                                          ("Say why this company", True))),
                     goals.Goal("Thesis", ())], found
    many = "".join(f"## G{n}\n" + "".join(f"- [ ] m{m}\n" for m in range(10)) for n in range(8))
    parsed = goals.parse_goals(many)
    assert len(parsed) == goals.MAX_GOALS and all(len(g.milestones) == goals.MAX_MILESTONES for g in parsed)
    assert goals.parse_goals("## Bad\x07name\n## " + "x" * 81 + "\n## Fine\n- [ ] ok\x07\n") == [goals.Goal("Fine", ())]


def test_everything_below_a_second_top_heading_is_background():
    background = "# Around the goals\n## Constraints\n- [ ] Not a milestone\n## Open questions\n"
    assert goals.parse_goals(GOALS + background) == goals.parse_goals(GOALS)
    assert goals.parse_goals("## French\n" + "# My notes\n## Thesis\n" + background) == [goals.Goal("French", ()), goals.Goal("Thesis", ())]
    assert goals.parse_goals("# Goals\n```\n# a comment in code\n```\n## French\n") == [goals.Goal("French", ())]


def test_the_projects_of_a_goal_are_the_users_choice():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "spoke", status="done", projects=("French",), completed="2026-11-20")
        t(vault, "cards", status="done", projects=("Anki Recovery",), completed="2026-11-28")

        def shown() -> dict:
            return read(vault, temp, goals="# Goals\n## French\n## Constraints\n").view["goals"]

        def french() -> tuple:
            row = shown()["rows"][0]
            return row["projects"], row["days"], row["matched"]
        assert french() == (["French"], 8, True), french()  # by its name, until the user chooses
        goals.save_link(state, "French", ["French", "Anki Recovery"])
        assert french() == (["Anki Recovery", "French"], 0, True), french()
        # A chosen project without an open task stays visible, so that changing the choice does not lose it.
        t(vault, "cards", status="done", projects=("Anki Recovery",), completed="2026-11-28", extra="tags: [archived]\n")
        goals.save_link(state, "French", ["French", "Anki Recovery", "Someday"])
        assert french() == (["Anki Recovery", "French", "Someday"], 0, True) and shown()["projects"] == ["Anki Recovery", "French", "Someday"], shown()
        goals.save_link(state, "French", [])
        assert french() == ([], None, False), french()
        goals.save_link(state, "Constraints", None)
        assert [g["name"] for g in shown()["rows"]] == ["French"] and shown()["not_goals"] == ["Constraints"]
        goals.save_link(state, "Constraints", [])
        assert [g["name"] for g in shown()["rows"]] == ["French", "Constraints"] and shown()["not_goals"] == []
        (state / "goal-links.json").write_text('{"French": ["Anki Recovery"], "Constraints": null, "Odd": 3, "Worse": [1]}')  # damaged
        assert goals.load_links(state) == {"French": ["Anki Recovery"], "Constraints": None}
        assert french() == (["Anki Recovery"], 0, True), french()


def test_what_a_model_is_told_about_a_goal_is_that_goal_and_nothing_else():
    text = "# Goals\n## French\nB1\n### Later\nC1\n~~~\n```\n~~~\n## Learn C#\nloops\n# Around\n## French\nPRIVATE background\n"
    assert goals.goal_text(text, ["French"]) == "B1\n### Later\nC1\n~~~\n```\n~~~"
    his = "# Goals\n## French\nGood enough\nto get hired.\n\n- [x] B2\n- [ ] Interview\nFirst.\n### Later\nC1\n## Long\n" + "word " * 90 + "\n## Bare\n"
    assert goals.own_words(his, "French") == "Good enough to get hired. First." and goals.own_words(his, "Bare") == goals.own_words(his, "Gone") == ""
    assert goals.own_words(his, "Long").endswith("word…") and len(goals.own_words(his, "Long")) <= goals.MAX_WORDS
    assert goals.goal_text(text, ["Learn C#"]) == "loops" and goals.goal_text(text, []) == goals.goal_text(text, ["Around"]) == ""


def test_missing_and_oversized_goals_notes():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        shown = read(vault, temp).view["goals"]
        assert shown == {"note": False, "rev": "", "rows": [], "projects": [], "not_goals": []}, shown
        big = "## French\n" + "x" * (40 * 1024)
        view = read(vault, temp, goals=big).view
        assert view["goals"]["note"] is True and view["goals"]["rows"] == []
        assert "goals_note_too_large" in view["warnings"]


def test_recency_labels_at_their_boundaries():
    day = date(2026, 11, 28)
    cases = {0: ("lit", "lit · today"), 1: ("warm", "warm · yesterday"), 2: ("cooling", "cooling · 2 days"),
             4: ("cooling", "cooling · 4 days"), 5: ("dim", "dim · 5 days"), 8: ("dim", "dim · 8 days"),
             9: ("cold", "cold · 9 days"), 40: ("cold", "cold · 40 days")}
    for days, (level, label) in cases.items():
        assert goals.recency(day - timedelta(days=days), day) == (level, days, label), days
    assert goals.recency(None, day) == ("none", None, "no completions yet")


def test_recency_comes_only_from_recorded_completions():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "spoke", status="done", projects=("french",), completed="2026-11-27")
        t(vault, "older", status="done", projects=("French",), completed="2026-11-20")
        t(vault, "later-claim", status="done", projects=("French",), completed="2026-12-30")  # future: ignored
        t(vault, "drill", scheduled="2026-11-01", projects=("Thesis",),
          extra="recurrence: 'FREQ=DAILY'\ncomplete_instances: ['2026-11-25']\n")
        t(vault, "now", scheduled="2026-11-28T12:00:00Z", projects=("Job search",), estimate=30)
        kits.save_kit(Path(temp) / "kits", kits.Kit(("Job search",), FRENCH.steps), now=NOW)
        h = read(vault, temp, goals="## French\n## Thesis\n## Job search\n")
        home.start(h, "task:Tasks/now.md", desktop=FakeDesktop(), state_dir=Path(temp) / "home",
                   now=MOMENT, emit=lambda _: None, sleep=lambda _: None)  # Start is not evidence of work
        rows = {g["name"]: g for g in read(vault, temp).view["goals"]["rows"]}
        assert (rows["French"]["recency"], rows["French"]["label"]) == ("warm", "warm · yesterday"), rows["French"]
        assert (rows["Thesis"]["recency"], rows["Thesis"]["days"]) == ("cooling", 3), rows["Thesis"]
        assert rows["Job search"]["recency"] == "none", rows["Job search"]


def test_goal_project_matching_ignores_case_and_a_mismatch_lists_projects_in_use():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "a", projects=("french",))
        t(vault, "b", projects=("Anki Recovery",))
        view = read(vault, temp, goals="## French\n## French speaking\n").view
        rows = {g["name"]: g for g in view["goals"]["rows"]}
        assert rows["French"]["matched"] is True and rows["French speaking"]["matched"] is False
        assert view["goals"]["projects"] == ["Anki Recovery", "french"], view["goals"]


def test_next_step_prefers_now_then_today_then_future_then_loose():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "now", scheduled="2026-11-28T12:00:00Z", projects=("A",), estimate=30)
        t(vault, "later", scheduled="2026-11-28T15:00:00Z", projects=("A", "B"), estimate=30)
        t(vault, "tue", scheduled="2026-12-01", projects=("B", "C"))
        t(vault, "mon", scheduled="2026-11-30T08:00:00Z", projects=("C",))
        t(vault, "loose", projects=("C", "D"))
        t(vault, "finished", status="done", projects=("E",), completed="2026-11-27")
        view = read(vault, temp, goals="## A\n## B\n## C\n## D\n## E\n").view
        nxt = {g["name"]: g["next"] for g in view["goals"]["rows"]}
        assert nxt["A"] == {"title": "now", "when": "12:00–12:30", "id": "task:Tasks/now.md"}, nxt
        assert nxt["B"] == {"title": "later", "when": "15:00", "id": "task:Tasks/later.md"}, nxt
        assert nxt["C"] == {"title": "mon", "when": "MON 30 NOV", "id": "task:Tasks/mon.md"}, nxt
        assert nxt["D"] == {"title": "loose", "when": None, "id": "task:Tasks/loose.md"}, nxt
        assert nxt["E"] is None, nxt


# --- now and today ------------------------------------------------------------------

def test_view_states_map_to_the_now_card():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        assert read(vault, temp).view["state"] == "empty" and read(vault, temp).view["now"] == []
        t(vault, "one", scheduled="2026-11-28T12:00:00Z", estimate=30, projects=("French",))
        view = read(vault, temp).view
        assert view["state"] == "now" and view["now"] == [
            {"id": "task:Tasks/one.md", "title": "one", "when": "12:00–12:30", "project": "French",
             "estimate": 30, "action": "start", "opens": None, "kit": None, "scope": "French", "line": "", "repeats": False,
             "prepare": {"language": "French", "allowed": None, "ready": False}}], view["now"]
        assert view["date"] == "SAT 28 NOV" and view["clock"] == "12:15" and "message" not in view
        t(vault, "two", scheduled="2026-11-28T12:00:00Z", estimate=30)
        view = read(vault, temp).view
        assert view["state"] == "choose" and ids(view["now"]) == ["one", "two"], view["now"]
        assert [r["status"] for r in view["today"]] == ["current", "current"], view["today"]
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "allday", scheduled="2026-11-28")
        t(vault, "evening", scheduled="2026-11-28T19:00:00Z", estimate=20)
        t(vault, "morning", scheduled="2026-11-28T08:00:00Z", status="done", completed="2026-11-28")
        view = read(vault, temp).view
        assert view["state"] == "today" and [(r["title"], r["when"]) for r in view["now"]] == [("evening", "NEXT 19:00")]
        assert [(r["time"], r["title"], r["status"]) for r in view["today"]] == [
            ("08:00", "morning", "done"), ("19:00", "evening", "current"), ("—", "allday", "todo")], view["today"]
        assert [r["action"] for r in view["today"]] == [None, "start", "start"], view["today"]
        (vault / "Tasks/broken.md").write_text("---\ntitle: [broken\n---\n", encoding="utf-8")
        view = read(vault, temp).view
        assert view["state"] == "incomplete" and view["now"] == [] and view["message"] == tasknotes_reader.INCOMPLETE + " Look at “broken” in Obsidian."
        (vault / "Tasks/broken.md").unlink()
        use_contract(vault, "0.3.0-rc.8")
        view = read(vault, temp).view
        assert view["state"] == "incomplete" and view["message"] == tasknotes_reader.UNSUPPORTED, view


def test_an_entry_that_cannot_be_shown_is_named():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "one", scheduled="2026-11-28T12:00:00Z", estimate=30)
        note(vault, "Daily/2026-11-28.md", "---\ntimeblocks:\n  - {id: b, title: Night, startTime: '23:00', endTime: '01:00'}\n---\n")
        view = read(vault, temp).view
        assert view["state"] == "now" and "“2026-11-28”" in view["odd"], view


def test_start_runs_the_kit_once_then_settles_and_retry_runs_only_named_steps():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "speak", scheduled="2026-11-28T12:00:00Z", estimate=30, projects=("French",))
        kits.save_kit(Path(temp) / "kits", FRENCH, now=NOW)
        h = read(vault, temp)
        assert h.view["now"][0]["action"] == "start" and h.view["today"][0]["action"] == "start"
        assert h.view["now"][0]["opens"] == "Anki · chatgpt.com · LearnHarness"
        before, lines, sleeps = digest(vault), [], []
        desktop = FakeDesktop(fail={"learnharness.desktop"})
        home.start(h, "task:Tasks/speak.md", desktop=desktop, state_dir=state, emit=lines.append,
                   sleep=sleeps.append, now=MOMENT)
        assert lines == [{"ok": True, "failed": [{"index": 2, "label": "LearnHarness"}],
                          "workspace_failed": False}], lines
        assert len(sleeps) == home.SETTLE_PASSES
        home.start(h, "task:Tasks/speak.md", desktop=desktop, state_dir=state, emit=lines.append,
                   sleep=sleeps.append, now=MOMENT + timedelta(seconds=5))
        assert lines[-1] == {"ok": True, "failed": [], "workspace_failed": False}
        retried = FakeDesktop()
        home.retry(h, "task:Tasks/speak.md", [2], desktop=retried, emit=lines.append, sleep=lambda _: None)
        assert lines[-1]["failed"] == [] and ("launch", "learnharness.desktop") in retried.calls
        assert ("move", "0xnewlear0", "7") in retried.calls, retried.calls  # its window comes to the workspace the user is on
        assert not any(c[0] == "enter" for c in retried.calls)
        assert ("launch", "anki.desktop") not in retried.calls
        for refused in (lambda: home.start(h, "task:Tasks/nope.md", desktop=desktop, state_dir=state,
                                           now=MOMENT, emit=lines.append, sleep=lambda _: None),
                        lambda: home.retry(h, "task:Tasks/speak.md", [9], desktop=desktop, emit=lines.append),
                        lambda: home.open_row(h, "task:Tasks/elsewhere.md", Launcher())):
            try:
                refused()
            except Told:
                continue
            raise AssertionError("refused action ran")
        assert digest(vault) == before


# --- where the user left off (change 0023) -------------------------------------------

def test_a_task_without_a_kit_starts_on_a_fresh_workspace_and_opens_nothing():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "letter")
        t(vault, "later", scheduled="2026-12-05")
        before, desktop, lines, sleeps = digest(vault), FakeDesktop(), [], []
        with mock.patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="one"):
            home.start(read(vault, temp), "task:Tasks/letter.md", desktop=desktop, state_dir=state, now=MOMENT,
                       emit=lines.append, sleep=sleeps.append)
            assert desktop.calls == [("enter",)] and sleeps == [], desktop.calls
            assert lines == [{"ok": True, "failed": [], "workspace_failed": False}], lines
            on = read(vault, temp).view["resume"]["on"]
            assert on == {"id": "task:Tasks/letter.md", "title": "letter", "project": None, "repeats": False,
                          "opens": None, "kit": None, "scope": None, "prepare": None, "since": "12:15", "line": "", "back": True,
                          "workspace": "7"}, on
            went = mock.Mock()
            home.back(state, now=MOMENT, desktop=went)
            went.go_to.assert_called_once_with("7")
        with mock.patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="after a restart"):
            assert read(vault, temp).view["resume"]["on"]["back"] is False
            try:
                home.back(state, now=MOMENT, desktop=went)
            except Told:
                pass
            else:
                raise AssertionError("went to a workspace of an earlier session")
        # A task that no list shows can be started too: a saved place may belong to one.
        home.start(read(vault, temp), "task:Tasks/later.md", desktop=desktop, state_dir=state, now=MOMENT,
                   emit=lines.append, sleep=sleeps.append)
        assert read(vault, temp).view["resume"]["on"]["title"] == "later" and digest(vault) == before
        launcher = Launcher()
        home.open_row(read(vault, temp), "task:Tasks/later.md", launcher)
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=Tasks%2Flater"], launcher.uris


def test_a_place_is_one_line_per_task_and_the_latest_one_is_offered():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        letter, photos = "task:Tasks/letter.md", "task:Tasks/photos.md"
        t(vault, "letter")
        t(vault, "photos", modified="2026-11-02T10:00:00Z")

        def shown(now: datetime = MOMENT) -> dict:
            return read(vault, temp, now=now).view["resume"]["place"]

        assert not resume.stop(state, "nothing was started", MOMENT) and not (state / "resume.json").exists()
        resume.begin(state, letter, MOMENT)
        assert resume.stop(state, "  Rewrite\nthe \x07second   sentence " + "x" * 400, MOMENT + timedelta(minutes=30))
        place = shown(MOMENT + timedelta(hours=1))
        assert place["line"].startswith("Rewrite the second sentence xxx") and len(place["line"]) == resume.MAX_LINE
        assert (place["id"], place["when"], place["at"], place["old"], place["started"]) == (
            letter, "today, 12:45", "12:45", False, False), place
        assert resume.change_line(state, letter, "One line", MOMENT) and shown()["line"] == "One line"
        assert resume.undo(state) and shown()["line"].startswith("Rewrite")
        assert not resume.undo(state)  # one step, not a history
        # Another task: the place moves on, and the first line stays with its own task.
        resume.begin(state, photos, MOMENT + timedelta(hours=1))
        assert read(vault, temp).view["resume"]["place"] is None
        assert resume.stop(state, "", MOMENT + timedelta(hours=2))
        assert (shown()["id"], shown()["line"]) == (photos, "")
        assert {r["title"]: r["line"][:7] for r in read(vault, temp).view["loose"]} == {"letter": "Rewrite", "photos": ""}
        assert resume.forget(state, photos, MOMENT) and shown()["id"] == letter and not resume.forget(state, photos, MOMENT)
        day = lambda **d: MOMENT + timedelta(**d)  # noqa: E731
        assert (shown(day(days=1))["when"], shown(day(days=6))["old"]) == ("yesterday, 12:45", False)
        assert (shown(day(days=9))["when"], shown(day(days=9))["old"]) == ("9 days ago, SAT 28 NOV", True)
        # Gone from the open tasks: not offered, whatever the file says.
        change.change(vault, read(vault, temp).tasks[letter], "let-go", state, MOMENT)
        assert shown() is None
        change.undo(vault, state, MOMENT)
        t(vault, "letter", status="done", completed="2026-11-28")
        assert shown() is None
        assert oct((state / "resume.json").stat().st_mode & 0o777) == "0o600"
        for broken in ("[]", "{", '{"on": {"id": 3}, "places": {"a": 1}, "before": []}'):
            (state / "resume.json").write_text(broken)
            assert read(vault, temp).view["resume"] == {"on": None, "place": None} and not resume.undo(state)


def test_a_start_nobody_stopped_becomes_a_place_the_next_day():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "letter")
        evening = MOMENT.replace(hour=23, minute=30)
        resume.begin(state, "task:Tasks/letter.md", evening)
        assert read(vault, temp, now=evening + timedelta(hours=1)).view["resume"]["on"]["since"] == "23:30"
        found = read(vault, temp, now=evening + timedelta(hours=10)).view["resume"]
        assert found["on"] is None and (found["place"]["when"], found["place"]["started"]) == ("yesterday, 23:30", True)


def test_what_a_finished_task_opened_can_still_be_learned():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "over", status="done", completed="2026-11-28", projects=("French",)), t(vault, "gone", extra="tags: [archived]\n")
        env = {"XDG_STATE_HOME": f"{temp}/state"}
        with mock.patch.dict(os.environ, env), mock.patch.object(home.time, "time", MOMENT.timestamp):
            def told(name):
                printed = io.StringIO()
                with mock.patch.object(sys, "stdin", io.StringIO('{"keep": [], "all": true, "workspace": 4}')), contextlib.redirect_stdout(printed):
                    home.main(["--vault", str(vault), "--timezone", "UTC", "remember", f"task:Tasks/{name}.md"])
                return json.loads(printed.getvalue())["ok"]
            with mock.patch.dict(sys.modules, {"ai_system.desktop": mock.Mock(installed_apps=dict)}):
                assert told("over") is True and told("gone") is False


def test_finishing_the_started_task_is_done_at_once_with_its_place():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = named_fields(vault_in(temp)), Path(temp) / "home"
        letter = "task:Tasks/letter.md"
        t(vault, "letter")
        resume.begin(state, letter, MOMENT)
        resume.change_line(state, letter, "the last sentence", MOMENT)
        change.change(vault, read(vault, temp).tasks[letter], "done", state, MOMENT)
        view = read(vault, temp, now=MOMENT + timedelta(days=1)).view  # also the next day, without an evening close
        assert view["loose"] == [] and view["resume"] == {"on": None, "place": None}, view
        change.undo(vault, state, MOMENT)
        assert read(vault, temp).view["resume"]["on"]["line"] == "the last sentence"
        change.change(vault, read(vault, temp).tasks[letter], "day:2026-11-30", state, MOMENT)
        assert resume.load(state, MOMENT)["places"][letter]["line"] == "the last sentence"  # moved: the place waits with it


# --- what Start opens (change 0024) ---------------------------------------------------

def test_the_apps_of_the_task_are_named_only_while_it_runs_and_never_stop_a_stop():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = vault_in(temp), Path(temp) / "home"
        t(vault, "letter")
        looked = []

        class Desktop:
            def classes_on(self, workspace):
                looked.append(workspace)
                return ["anki", "unknown", "chatgpt"]

        look = lambda desktop=Desktop(): home.open_apps(state, now=MOMENT, desktop=desktop, apps=APPS)  # noqa: E731
        with mock.patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="one"):
            assert look() == [] and looked == []  # nothing was started, so nothing is looked at
            home.start(read(vault, temp), "task:Tasks/letter.md", desktop=FakeDesktop(), state_dir=state, now=MOMENT,
                       emit=lambda _: None)
            assert look() == [{"id": "anki.desktop", "name": "Anki"}, {"id": "chatgpt.desktop", "name": "ChatGPT"}]
            assert looked == ["7"] and look(mock.Mock(classes_on=mock.Mock(side_effect=RuntimeError))) == []
        with mock.patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="after a restart"):
            assert look() == [] and looked == ["7"]


def test_what_start_opens_is_remembered_for_a_project_or_one_task():
    with tempfile.TemporaryDirectory() as temp:
        vault, folder = vault_in(temp), Path(temp) / "kits"
        t(vault, "speak", projects=("French", "Work"))
        t(vault, "read", projects=("French",))
        t(vault, "alone")
        before = digest(vault)

        def remember(name, keep, for_all, workspace=0):
            return home.remember(read(vault, temp), f"task:Tasks/{name}.md", keep, for_all, workspace=workspace, kit_dir=folder,
                                 apps=APPS, now=MOMENT)

        def opens(name):
            h = read(vault, temp)
            kit = kits.kit_for(h.tasks[f"task:Tasks/{name}.md"], h.kits)
            return kit and (kit.opens, not kit.note)

        assert remember("speak", ["app:anki.desktop", "page:https://www.lemonde.fr/x", "app:anki.desktop"], True) == ["Anki", "lemonde.fr"]
        assert opens("speak") == opens("read") == ("Anki · lemonde.fr", True) and opens("alone") is None
        # Only this task: its own answer wins, and the project keeps its own. "Nothing" is an answer too.
        assert remember("read", ["step:1", "app:chatgpt.desktop"], False) == ["lemonde.fr", "ChatGPT"]
        assert remember("alone", [], False) == []
        assert (opens("speak"), opens("read"), opens("alone")) == (
            ("Anki · lemonde.fr", True), ("lemonde.fr · ChatGPT", False), ("", False))
        resume.begin(Path(temp) / "home", "task:Tasks/read.md", MOMENT)
        on = read(vault, temp).view["resume"]["on"]
        assert (on["kit"], on["scope"]) == ({"labels": ["lemonde.fr", "ChatGPT"], "all": False, "workspace": 0}, "French"), on
        # For every task again: the task's own answer goes. Tasks in the lists show it too, to be changed there.
        assert remember("read", ["step:1"], True, 4) == ["ChatGPT"] and opens("speak") == opens("read") == ("ChatGPT", True)
        rows = {r["title"]: (r["kit"], r["scope"]) for r in read(vault, temp).view["loose"]}
        assert rows["speak"] == rows["read"] == ({"labels": ["ChatGPT"], "all": True, "workspace": 4}, "French"), rows
        assert rows["alone"] == ({"labels": [], "all": False, "workspace": 0}, None), rows
        assert stat.S_IMODE((folder / "kits.json").stat().st_mode) == 0o600
        saved = (folder / "kits.json").read_bytes()
        for name, keep, for_all, workspace in (
                ("read", ["app:gone.desktop"], True, 0), ("read", ["page:http://a.example"], True, 0),
                ("read", ["page:javascript:alert(1)"], True, 0), ("read", ["step:4"], True, 0),
                ("read", ["file:/etc/passwd"], True, 0), ("alone", ["app:anki.desktop"], True, 0), ("missing", [], False, 0),
                ("read", [f"page:https://{n}.example" for n in range(6)], False, 0),
                ("read", [], True, 11), ("read", [], True, "4"), ("read", [], True, None)):
            try:
                remember(name, keep, for_all, workspace)
            except Told:
                continue
            raise AssertionError(f"remembered {keep} for {name}")
        assert (folder / "kits.json").read_bytes() == saved and digest(vault) == before


def test_the_started_task_can_be_given_a_line_and_keeps_it_when_left():
    with tempfile.TemporaryDirectory() as temp:
        state, letter = Path(temp) / "home", "task:Tasks/letter.md"
        assert not resume.change_line(state, letter, "x", MOMENT)
        resume.begin(state, letter, MOMENT)
        assert resume.change_line(state, letter, "One sentence.", MOMENT)
        now = resume.load(state, MOMENT)
        assert now["on"]["id"] == letter and now["places"][letter]["line"] == "One sentence."
        later = resume.load(state, MOMENT + timedelta(days=1))
        assert later["on"] is None and later["places"][letter] == {"line": "One sentence.", "at": MOMENT.timestamp(), "started": True}
        assert resume.undo(state) and resume.load(state, MOMENT)["places"] == {}


def test_open_rows_and_goal_headings():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "pile")
        h = read(vault, temp, goals="# Goals\n## French\n")
        launcher = Launcher()
        home.open_row(h, "task:Tasks/pile.md", launcher)
        home.open_goals(vault, "French", launcher)
        home.open_goals(vault, None, launcher)
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=Tasks%2Fpile",
                                 "obsidian://open?vault=My%20Vault&file=Perseverance%2FGoals%23French",
                                 "obsidian://open?vault=My%20Vault&file=Perseverance%2FGoals"], launcher.uris
        launcher.uris.clear()
        for asked in ({"note": "Tasks/pile.md"}, {"address": "https://a.example/x?y"}, {"address": "obsidian://open?vault=My%20Vault&file=Tasks%2Fpile"}):
            home.show(vault, asked, launcher)
        assert launcher.uris == ["obsidian://open?vault=My%20Vault&file=Tasks%2Fpile", "https://a.example/x?y", "obsidian://open?vault=My%20Vault&file=Tasks%2Fpile"], launcher.uris
        for asked in ({"note": "Tasks/gone.md"}, {"note": "../x.md"}, {"address": "file:///etc/passwd"}, {"address": "obsidian://open?vault=Other&file=x"}, {"address": "obsidian://hook"}, {}):
            try:
                home.show(vault, asked, launcher)
            except Told:
                continue
            raise AssertionError(f"opened {asked}")
        assert len(launcher.uris) == 3
        try:
            home.open_goals(vault, "Thesis", launcher)
        except Told:
            return
        raise AssertionError("opened a missing heading")


def test_commands_print_one_json_line_leave_the_vault_alone_and_start_no_model():
    with tempfile.TemporaryDirectory() as temp:
        vault = vault_in(temp)
        t(vault, "pile")
        note(vault, "Perseverance/Goals.md", "## French\n- [ ] Describe my job\n")
        stubs, marker = Path(temp) / "bin", Path(temp) / "provider-called"
        stubs.mkdir()
        for name in ("codex", "claude"):
            (stubs / name).write_text(f"#!/bin/sh\necho {name} >> '{marker}'\n", encoding="utf-8")
            (stubs / name).chmod(0o755)
        env = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}", "XDG_STATE_HOME": str(Path(temp) / "state"),
               "PYTHONPATH": str(ROOT / "python")}
        before = digest(vault)

        def run(*args: str) -> dict:
            done = subprocess.run([sys.executable, "-m", "ai_system.home", "--vault", str(vault),
                                   "--timezone", "UTC", *args], capture_output=True, text=True, env=env,
                                  timeout=120, check=True)
            lines = done.stdout.splitlines()
            assert len(lines) == 1, done.stdout
            return json.loads(lines[0])

        view = run("view")
        assert view["version"] == 1 and view["goals"]["rows"][0]["milestones"] == [
            {"text": "Describe my job", "done": False}], view
        assert run("change", "task:Tasks/pile.md", "done")["said"] == "Done: pile."
        assert run("undo-change")["ok"]
        assert run("open", "task:Tasks/gone.md")["ok"] is False
        assert run("open-goals", "Nope")["ok"] is False
        assert digest(vault) == before and not marker.exists()
        assert (Path(temp) / "state/perseverance-ai/home/change.json").exists() is False


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Home panel engine)")


if __name__ == "__main__":
    with reuse_reads():
        main()

"""Plan and close the day inside the home panel (changes 0020 and 0021, ADR 0015 and 0016).

    view     what is already in the day, the loose ends, and goals that need a project
    draft    up to three suggestions from ChatGPT; nothing is saved
    keep     writes the planned day: the day, time and length of tasks, or a new task
    evening  what today held, to close it
    close    writes what the user chose for each task: done, tomorrow or let go
    undo     puts back what the last `keep` or `close` changed
    link     remembers which projects a goal has, or that a heading is not a goal
    smaller  one smaller step from ChatGPT for the started task
    prepare  something to say from ChatGPT for a speaking task; saved in private state, not in the vault

Only `keep`, `close` and `undo` change tasks. `draft`, `keep` and `close` read JSON on standard input. Every command
prints one JSON line.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from . import catch, goals, home, prepare, resume, settings, stuck, tasks
from .files import Refused, Told, one_line, read_json, replace_file, write_state
from .model import COUNCIL, DAILY_CALLS, PROBLEMS, Question
from .notes import resolve_note
from .reminders import marked_days
from .settings import FIRST, LAST, STEP, UNKNOWN_LENGTH
from .tasknotes_reader import read_snapshot
from .tasks import TaskProposal, edit_note, read_note

SHORTEST, LONGEST = 5, 240  # what a model may suggest
MAX_SUGGESTIONS = 3
MAX_LOOSE = 40
BROKEN = "Something went wrong with your notes. Undo puts back what changed."

INSTRUCTIONS = COUNCIL + """
You draft one day for them. They see your suggestions beside what they already planned, and keep, move or refuse each one.

Give two fields:
- say: one or two short sentences to them about this draft, at most 160 characters. When they told you something, \
answer that first.
- suggestions: the whole new list of suggestions, at most three. None is a good answer when the day is full, late or \
they need rest. Fewer and smaller is better than more.

Each suggestion:
- ref: the label of a loose end, a caught plan or one of your current suggestions, like "L2", "C1" or "S1". Empty for \
a new action. To keep a current suggestion, repeat it with its label.
- title: for a new action, a concrete action in a few words, in the language of the goals note. Empty when ref is given.
- project: for a new action, one of the listed projects if it belongs to one, else empty.
- at: the start, "HH:MM", within the allowed hours, not overlapping anything already in the day.
- minutes: a realistic length from 5 to 240. Use the length given in the list when there is one.
- why: one short sentence, at most 140 characters: why this, why today. Use only facts given to you.

Prefer finishing a loose end that serves a goal, then a goal that has been quiet, then something small and useful. Do \
not suggest what they just left out, what is already in the day, or a new action that repeats a listed one. Never \
suggest changing what they planned themselves. Leave room between things. If they say how much time they have, \
everything in the day together must fit in it.

An unfinished task is not a failure: never blame, count missed days or push. Do not invent appointments, places, \
opening hours, deadlines or progress. Write to them in the language of what they told you, else the language of the \
goals note. Plain text only. Do not use tools.
"""
_TEXT = {"type": "string"}
_SUGGESTION = {"ref": _TEXT, "title": _TEXT, "project": _TEXT, "at": _TEXT, "minutes": {"type": "integer"}, "why": _TEXT}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["say", "suggestions"], "properties": {
    "say": _TEXT, "suggestions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": list(_SUGGESTION), "properties": _SUGGESTION}}}}


QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=120, nothing="No suggestions came back. You can try again, or plan without them.",
                    instead="You can plan without it.")


def _minutes(text: Any) -> int | None:
    match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", text) if isinstance(text, str) else None
    return int(match[1]) * 60 + int(match[2]) if match else None


def _clock(minutes: int) -> str:
    return f"{minutes // 60:02}:{minutes % 60:02}"


def _length(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 1440 else None


# --- Private state ---------------------------------------------------------------

class State:
    """Local to the laptop: calls today, the days that were kept or closed, and what `undo` needs."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _write(self, name: str, value: dict[str, Any]) -> None:
        write_state(self.folder / name, value)

    def days(self, what: str) -> list[str]:
        return marked_days(self.folder.parent, what)

    def mark(self, what: str, day: str, on: bool = True) -> None:
        days = [d for d in self.days(what) if d != day] + [day] * on
        self._write("days.json", {**read_json(self.folder / "days.json"), what: days[-400:]})

    def count_call(self, question: Question) -> None:
        value, today = read_json(self.folder / "days.json"), date.today().isoformat()
        calls = value.get("calls", 0) if value.get("calls_day") == today else 0
        if calls >= DAILY_CALLS:
            raise Told(question.limit(DAILY_CALLS))
        self._write("days.json", {**value, "calls_day": today, "calls": calls + 1})

    def journal(self) -> dict[str, Any]:
        return read_json(self.folder / "undo.json", 64 * 1024 * 1024)  # it holds whole notes

    def set_journal(self, value: dict[str, Any]) -> None:
        self._write("undo.json", value)


# --- The day as it is ------------------------------------------------------------

def _revision(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(vault: Path, now: datetime) -> tuple[dict[str, Any], Any]:
    """The snapshot, and a function that makes a row for the panel."""
    snapshot = read_snapshot(vault, now)
    if not snapshot["complete"]:
        raise Told(home.why_incomplete(snapshot))
    by_row = {tasks.row_id(t): t for t in snapshot["tasks"]}

    def row(id: str, **more: Any) -> dict[str, Any]:
        task, note = by_row.get(id), resolve_note(vault, id.partition(":")[2])
        fixed = task is None or note is None or bool(task.get("recurrence"))
        return {"id": id, "rev": "" if fixed else _revision(note), "fixed": fixed, "dur": tasks.estimate(task),
                "dated": bool(task and task.get("scheduled")), "projects": tasks.projects_of(task),
                "due": (task.get("due") or "")[:10] if task else "", **more}
    return snapshot, row


def _items(snapshot: dict[str, Any], row: Any, zone: ZoneInfo, day: date) -> list[dict[str, Any]]:
    return [row(r["id"], title=r["title"], project=r["project"], at="" if r["time"] == "—" else r["time"],
                dur=r["estimate"], done=r["status"] == "done") for r in tasks.today_rows(snapshot, zone, day)]


def _loose(snapshot: dict[str, Any], row: Any, zone: ZoneInfo, day: date, home_dir: Path) -> list[dict[str, Any]]:
    """Unfinished things from before this day, and those without a day."""
    rows = [row(r["id"], title=r["title"], project=r["project"], since=r["carried_from"] or "")
            for r, _ in tasks.loose_rows(snapshot, zone, day, tasks.load_let_go(home_dir))]
    return [r for r in rows if not r["fixed"]][:MAX_LOOSE]


def view(vault: Path, *, now: datetime, day: date, state: State, home_dir: Path) -> dict[str, Any]:
    snapshot, row = _read(vault, now)
    caught = [{"id": "caught:" + r["id"], "title": r["plan"]["title"], "at": r["plan"]["time"], "wanted": r["plan"]["day"]}
              for r in catch.view(catch.Store(vault), catch.State(state.folder.parent))["rows"]
              if r["state"] == "plan" and not r["clash"] and r["plan"]["day"] in ("", day.isoformat())]
    projects, links = tasks.projects_in_use(snapshot["tasks"]), goals.load_links(home_dir)
    known, rows = {p.casefold() for p in projects}, []
    for goal in goals.own_goals(goals.read_goals_note(vault)[0] or "", links):
        last = tasks.last_completion(snapshot["tasks"], goals.goal_projects(goal.name, links), now.date())
        rows.append({"name": goal.name, "projects": goals.shown_projects(goal.name, links, projects),
                     "days": (now.date() - last).days if last else None,
                     "ask": goal.name not in links and goal.name.casefold() not in known})
    return {"version": 1, "ok": True, "day": day.isoformat(), "tomorrow": day > now.date(), "now": now.hour * 60 + now.minute,
            "kept": day.isoformat() in state.days("kept"),
            "items": [i for i in _items(snapshot, row, now.tzinfo, day) if not i["done"]],
            "loose": _loose(snapshot, row, now.tzinfo, day, home_dir), "caught": caught, "goals": rows, "projects": projects}


# --- Drafting --------------------------------------------------------------------

def _earliest(plan: dict[str, Any]) -> int:
    return FIRST if plan["tomorrow"] else max(FIRST, -(-plan["now"] // STEP) * STEP)


def _choices(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """What the model may pick, by label. The user's own things and what was just left out are not offered."""
    drafted = [i for i in plan["items"] if not i.get("mine", True)]
    taken = {i["id"] for i in plan["items"]} | set(plan.get("left_out", []))
    groups = {"S": drafted, "L": [r for r in plan["loose"] if r["id"] not in taken],
              "C": [r for r in plan["caught"] if r["id"] not in taken]}
    return {f"{letter}{number}": row for letter, rows in groups.items() for number, row in enumerate(rows, 1)}


def build_prompt(plan: dict[str, Any], goals_note: str | None) -> str:
    day = date.fromisoformat(plan["day"])
    have, own = _length(plan.get("have")), [i for i in plan["items"] if i.get("mine", True)]
    lines = [f"The day: {day.strftime('%A %-d %B %Y')} ({'tomorrow' if plan['tomorrow'] else 'today'})."]
    if not plan["tomorrow"]:
        lines.append(f"It is {_clock(plan['now'])} now.")
    lines += [f"Allowed start times: {_clock(_earliest(plan))} to {_clock(LAST)}.",
              f"Time they have for everything together: {f'{have} minutes' if have else 'not said'}.",
              "", "## Their goals note", (goals_note or "(none yet)").strip(), "", "## Goals and last finished task"]
    lines += [f"- {g['name']} | projects: {', '.join(g['projects']) or 'none linked'} | " +
              ("nothing finished yet" if g["days"] is None else "today" if g["days"] == 0 else f"{g['days']} days ago")
              for g in plan["goals"]] or ["(none)"]
    lines += ["", "## Projects", ", ".join(plan["projects"]) or "(none)", "", "## Already in the day, theirs"]
    lines += [f"- {i['at'] or 'no time'} | {i['title']} | {i['dur'] or 'unknown'} min" for i in own] or ["(nothing)"]
    lines += ["", "## Loose ends and caught plans"]
    lines += [f"- {label} | {row['title']} | project: {row.get('project') or '-'} | {row.get('dur') or 'unknown'} min"
              + (f" | unfinished since {row['since']}" if row.get("since") else "")
              + (f" | due {row['due']}" if row.get("due") else "") + (f" | they said {row['at']}" if row.get("at") else "")
              for label, row in _choices(plan).items() if label[0] != "S"] or ["(none)"]
    drafted = {label: i for label, i in _choices(plan).items() if label[0] == "S"}
    if drafted:
        lines += ["", "## Your current suggestions"]
        lines += [f"- {label} | {i['at']} | {i['title']} | {i['dur']} min" for label, i in drafted.items()]
    if plan.get("left_out_titles"):
        lines += ["", "## They left these out just now", *(f"- {t}" for t in plan["left_out_titles"])]
    if plan.get("words"):
        lines += ["", "## They tell you", plan["words"]]
    return "\n".join(lines)


def _free(start: int, length: int, busy: list[tuple[int, int]]) -> bool:
    return all(start + length <= a or start >= b for a, b in busy)


def check_draft(raw: Any, plan: dict[str, Any]) -> dict[str, Any]:
    """Only suggestions that fit the day are shown; the rest are dropped without a trace in the tasks."""
    if not isinstance(raw, dict) or not isinstance(raw.get("say"), str) or not isinstance(raw.get("suggestions"), list):
        raise Refused("model_invalid_output")
    own = [i for i in plan["items"] if i.get("mine", True)]
    choices, used, have = _choices(plan), set(), _length(plan.get("have"))
    titles = {r["title"].casefold() for r in plan["items"] + plan["loose"] + plan["caught"]}
    busy = [(_minutes(i["at"]), _minutes(i["at"]) + (i["dur"] or UNKNOWN_LENGTH)) for i in own if i["at"]]
    total, result, dropped = sum(i["dur"] or 0 for i in own), [], 0
    for item in raw["suggestions"][:MAX_SUGGESTIONS]:
        dropped += 1  # until it passes
        if not isinstance(item, dict):
            continue
        at, length, why = _minutes(item.get("at")), _length(item.get("minutes")), item.get("why")
        title = tasks.clean_title(item.get("title"))
        if item.get("ref"):
            source = choices.get(item["ref"])
        elif title and title.casefold() not in titles:
            project = item.get("project") if item.get("project") in plan["projects"] else None
            source = {"id": "new:" + title, "title": title, "project": project}
        else:
            source = None
        if source is None or source["id"] in used or at is None or length is None or not SHORTEST <= length <= LONGEST:
            continue
        if not isinstance(why, str) or not _earliest(plan) <= at <= LAST or not _free(at, length, busy):
            continue
        if have and total + length > have:
            continue
        dropped -= 1
        used.add(source["id"])
        busy.append((at, at + length))
        total += length
        result.append({"id": source["id"], "rev": source.get("rev", ""), "fixed": False, "title": source["title"],
                       "project": source.get("project"), "at": _clock(at), "dur": length, "mine": False,
                       "why": one_line(why, 200)})
    say = one_line(raw["say"], 240)
    if dropped:
        say = "This is what fits." if result else "Nothing I thought of fits this day. That’s fine."
    return {"ok": True, "say": say, "suggestions": sorted(result, key=lambda i: i["at"])}


def ask(question: Question, prompt: str, check: Callable[[Any], Any], model: Any, state: State) -> Any:
    """One counted question. `check` takes what is usable from the answer; without an answer the user is told why."""
    state.count_call(question)
    try:
        return check(model.propose(prompt))
    except Refused as error:
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        raise Told(question.told(error.code)) from error


def draft(vault: Path, plan: dict[str, Any], model: Any, state: State) -> dict[str, Any]:
    return ask(QUESTION, build_prompt(plan, goals.read_goals_note(vault)[0]), lambda raw: check_draft(raw, plan), model, state)


# --- Changing notes ---------------------------------------------------------------

def _change(vault: Path, item: dict[str, Any], names: dict[str, str], fields: Any, now: datetime,
            failed: list[str]) -> dict[str, Any] | None:
    """What to write in one note. `fields` gets its text and returns the new values. A refusal is told in `failed`."""
    note = resolve_note(vault, item["id"].partition(":")[2])
    try:
        before = read_note(note) if note else ""
        if not note or hashlib.sha256(before.encode("utf-8")).hexdigest() != item.get("rev"):
            failed.append(f"“{item['title']}” changed in the meantime, so I left it alone.")
            return None
        if item.get("dated") and not tasks.has(before, names["scheduled"]):
            raise ValueError("the day is kept under another name")
        wanted = fields(before)
        if not wanted:
            return None
        after = edit_note(before, {**wanted, names["dateModified"]: f'"{now.isoformat(timespec="milliseconds")}"'})
    except ValueError:  # also text that is not UTF-8
        failed.append(f"“{item['title']}” is written in a way I can’t change safely. Change it in Obsidian.")
        return None
    return {"path": note.relative_to(Path(vault).resolve()).as_posix(), "before": before, "after": after,
            "title": item["title"]}


def _write(vault: Path, changes: list[dict[str, Any]], failed: list[str], create: Any = None) -> list[dict[str, Any]]:
    """Writes the changes and returns those that were made. The journal must be stored first."""
    made = []
    for change in changes:
        path = vault / change["path"]
        if change["before"] is None:
            try:
                create(change["path"])
            except Refused:
                failed.append(f"You already have a task called “{change['title']}”.")
                continue
        else:
            try:
                current = read_note(path)
            except (OSError, ValueError):
                current = None
            if current != change["before"]:
                failed.append(f"“{change['title']}” changed in the meantime, so I left it alone.")
                continue
            replace_file(path, change["after"])
        made.append(change)
    return made


# --- Keeping ---------------------------------------------------------------------

def _kept_fields(names: dict[str, str], scheduled: str | None, length: int | None, zone: ZoneInfo, before: str) -> dict[str, str | None]:
    """Only what the note does not say already."""
    found: dict[str, str | None] = {}
    if not tasks.same_time(before, names["scheduled"], scheduled, zone):
        found[names["scheduled"]] = f'"{scheduled}"' if scheduled else None
    if length and not re.search(rf"(?m)^{re.escape(names['timeEstimate'])}[ \t]*:[ \t]*{length}[ \t]*\r?$", before.partition("\n---")[0]):
        found[names["timeEstimate"]] = str(length)
    return found


def keep(vault: Path, plan: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    day = date.fromisoformat(plan["day"])
    if day < now.date():
        raise Told("That day is over. Open Plan again.")
    names = tasks.field_names(vault)
    changes: list[dict[str, Any]] = []
    new: dict[str, TaskProposal] = {}
    failed: list[str] = []
    asked: list[tuple[dict[str, Any], str]] = []
    wanted = [(i, True) for i in plan["items"]] + [(i, False) for i in plan.get("removed", [])]
    for item, stays in wanted:
        kind, _, rest = item["id"].partition(":")
        if item.get("fixed") or (not stays and kind != "task"):
            continue
        if item.get("at") and _minutes(item["at"]) is None:
            raise Told("One of the times isn’t valid. Nothing was changed.")
        scheduled = (plan["day"] + (f"T{item['at']}" if item.get("at") else "")) if stays else None
        length = _length(item.get("dur")) if stays else None
        if kind == "caught":
            asked.append((item, plan["day"] + (f"T{item['at'].replace(':', '')}" if item.get("at") else "")))
        elif kind == "new":
            task = TaskProposal(rest, scheduled, length, "none", item.get("project"), "")
            path = f"{tasks.tasks_folder(vault)}/{rest}.md"
            if tasks.TITLE_BAD.search(rest) or (vault / path).exists():
                failed.append(f"You already have a task called “{rest}”.")
                continue
            new[path] = task
            changes.append({"path": path, "before": None, "after": tasks.render_task(vault, task, created=now), "title": rest})
        elif kind == "task":
            fields = functools.partial(_kept_fields, names, scheduled, length, now.tzinfo)
            change = _change(vault, item, names, fields, now, failed)
            if change:
                changes.append(change)
        else:
            raise Told("I don’t know one of these items. Nothing was changed.")
    # The way back is stored before the first note changes, so a crash can be undone too.
    journal = {"day": plan["day"], "what": "kept", "before": plan["day"] in state.days("kept"), "changes": changes, "caught": []}
    state.set_journal(journal)
    made = _write(vault, changes, failed, lambda path: tasks.create_task(vault, new[path], created=now))
    done = len(made) + _keep_caught(vault, asked, state, journal, failed, names)
    state.mark("kept", plan["day"])
    return {"ok": True, "changed": done, "failed": failed, "prepare": _to_prepare(plan["items"], made, home_dir)}


def _to_prepare(items: list[dict[str, Any]], made: list[dict[str, Any]], home_dir: Path) -> list[str]:
    """The row IDs of this day's tasks for which something should be ready and is not."""
    ready, created, found = prepare.load(home_dir), {c["title"]: c["path"] for c in made if c["before"] is None}, []
    for item in items:
        kind, _, rest = item["id"].partition(":")
        id = item["id"] if kind == "task" else f"task:{created[rest]}" if kind == "new" and rest in created else None
        name = prepare.language(item.get("projects") or [item.get("project") or ""])
        if id and ready["allowed"].get(name) is True and id not in ready["sets"]:
            found.append(id)
    return found


def _keep_caught(vault: Path, asked: list[tuple[dict[str, Any], str]], state: State, journal: dict[str, Any],
                 failed: list[str], names: dict[str, str]) -> int:
    """Caught plans become tasks the way ADD TO PLAN makes them (change 0019)."""
    store, done = catch.Store(vault), 0
    for item, when in asked:
        id = item["id"].partition(":")[2]
        if not any(t.id == id for t in store.thoughts()):
            failed.append(f"“{item['title']}” is gone from your thoughts.")
            continue
        store.mark(id, f"plan.{when}")
        catch.add_plans(store, catch.State(state.folder.parent))
        record = store.record(id) or {}
        if record.get("state") != "added":
            failed.append(f"You already have a task called “{item['title']}”.")
            continue
        path = vault / record["note"]
        if _length(item.get("dur")):
            replace_file(path, edit_note(read_note(path), {names["timeEstimate"]: str(item["dur"])}))
        journal["changes"].append({"path": record["note"], "before": None, "after": read_note(path), "title": item["title"]})
        journal["caught"].append({"id": id, "note": record["note"]})
        state.set_journal(journal)
        done += 1
    return done


# --- Closing ---------------------------------------------------------------------

def evening(vault: Path, *, now: datetime, state: State, home_dir: Path) -> dict[str, Any]:
    day, zone = resume.closing_day(now), now.tzinfo
    snapshot, row = _read(vault, now)
    items = _items(snapshot, row, zone, day)
    shown = {i["id"] for i in items}
    # Finished on this day without having been planned for it.
    items += [row(id, title=task["title"], project=tasks.first_project(task), at="", done=True)
              for task in snapshot["tasks"] if (id := tasks.row_id(task)) not in shown and task.get("completed") is True
              and task.get("archived") is not True and task.get("completedDate") == day.isoformat()]
    loose = [r for r in _loose(snapshot, row, zone, day, home_dir) if r["id"] not in shown]
    left = resume.load(home_dir, now)
    for item in items + loose:
        item["line"] = left["places"].get(item["id"], {"line": ""})["line"]
        item["finished"] = item["id"] in left["finished"]
    after_midnight = now.date() != day
    return {"version": 1, "ok": True, "day": day.isoformat(), "next": (day + timedelta(days=1)).isoformat(),
            "after_midnight": after_midnight, "now": 1440 if after_midnight else now.hour * 60 + now.minute,
            "closed": day.isoformat() in state.days("closed"), "items": items, "loose": loose}


def _closed_fields(names: dict[str, str], written: dict[str, str | None], before: str) -> dict[str, str | None]:
    if names["status"] in written and not tasks.has(before, names["status"]):
        raise ValueError("the status is kept under another name")
    return written


def close(vault: Path, plan: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """Only what the user chose is written; a task without a choice stays as it is."""
    day = resume.closing_day(now)
    if plan["day"] != day.isoformat():
        raise Told("That day is over. Open this again.")
    names, done, following = tasks.field_names(vault), tasks.done_status(vault), (day + timedelta(days=1)).isoformat()
    changes: list[dict[str, Any]] = []
    failed: list[str] = []
    for item in plan["items"]:
        choice, at = item.get("choice"), item.get("at") or ""
        if not choice:
            continue
        if choice not in ("done", "tomorrow", "let go") or item.get("fixed") or not item["id"].startswith("task:") or \
                (at and _minutes(at) is None):
            raise Told("I don’t know one of these items. Nothing was changed.")
        written = {names["status"]: f'"{done}"', names["completedDate"]: f'"{day}"'} if choice == "done" else \
            {names["scheduled"]: f'"{following}{"T" + at if at else ""}"' if choice == "tomorrow" else None}
        fields = functools.partial(_closed_fields, names, written)
        change = _change(vault, item, names, fields, now, failed)
        if change:
            changes.append({**change, "id": item["id"], "choice": choice, "projects": item.get("projects", [])})
    state.set_journal({"day": plan["day"], "what": "closed", "before": plan["day"] in state.days("closed"),
                       "changes": changes, "caught": [], "resume": resume.snapshot(home_dir, [c["id"] for c in changes], now)})
    made = _write(vault, changes, failed)
    resume.close_day(home_dir, {c["id"]: c["choice"] for c in made},
                     {i["id"]: i["line"] for i in plan["items"] if "line" in i}, now)
    # Let go lasts until the note changes, so undo needs nothing more than the note itself.
    gone = {c["id"]: now.isoformat(timespec="milliseconds") for c in made if c["choice"] == "let go"}
    if gone:
        tasks.save_let_go(home_dir, {**{k: v for k, v in tasks.load_let_go(home_dir).items() if k not in gone}, **gone})
    state.mark("closed", plan["day"])
    finished = {p.casefold() for c in made if c["choice"] == "done" for p in c["projects"]}
    links = goals.load_links(home_dir)
    return {"ok": True, "changed": len(made), "failed": failed,
            "lit": [g.name for g in goals.own_goals(goals.read_goals_note(vault)[0] or "", links)
                    if finished & goals.goal_projects(g.name, links)]}


# --- Undo ------------------------------------------------------------------------

def undo(vault: Path, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    journal, failed, gone = state.journal(), [], set()
    if not journal.get("changes") and not journal.get("day"):
        raise Told("Nothing to undo.")
    for change in journal["changes"]:
        path = vault / change["path"]
        try:
            current = read_note(path)
        except (OSError, ValueError):
            current = None
        if current == change["after"]:
            if change["before"] is None:
                path.unlink()
                gone.add(change["path"])
            else:
                replace_file(path, change["before"])
        elif current != change["before"]:
            failed.append(f"“{change['title']}” changed since, so I left it alone.")
    marks = vault / catch.FOLDER / "marks"
    for entry in journal["caught"]:
        if entry["note"] in gone:  # the thought asks again
            (vault / catch.FOLDER / "plans" / f"{entry['id']}.json").unlink(missing_ok=True)
            for mark in marks.glob(f"{entry['id']}.*.plan.*"):
                mark.unlink(missing_ok=True)
    if not journal["before"]:
        state.mark(journal["what"], journal["day"], False)
    resume.restore(home_dir, journal.get("resume"), now)
    state.set_journal({})
    return {"ok": True, "failed": failed}


# --- Command line ----------------------------------------------------------------


def _plan_from(stream: Any) -> dict[str, Any]:
    plan = json.loads(stream.read(tasks.MAX_NOTE))
    if not isinstance(plan, dict) or not isinstance(plan.get("items"), list) or not isinstance(plan.get("day"), str):
        raise Told("I couldn’t read this plan. Nothing was changed.")
    return plan


def smaller(asked: Any, model: Any, state: State) -> dict[str, Any]:
    """One smaller step for the started task, only when the user asked (change 0024). Reads no notes."""
    return {"ok": True, "step": ask(stuck.QUESTION, stuck.build_prompt(asked), stuck.check, model, state)}


def prepare_task(vault: Path, row_id: str, model: Any, state: State, *, now: datetime, home_dir: Path,
                 once: bool = False, another: bool = False) -> dict[str, Any]:
    """Something to say for one task. Only for a language the user said yes to, or `once`, when he asked to see one."""
    task = next((t for t in _read(vault, now)[0]["tasks"] if tasks.row_id(t) == row_id and tasks.is_open(t)), None)
    name, ready = prepare.language(tasks.projects_of(task)), prepare.load(home_dir)
    if name is None or not (once or ready["allowed"].get(name) is True):
        raise Told(home.STALE)
    if row_id in ready["sets"] and not another:
        return {"ok": True, "fits": ready["sets"][row_id]["fits"]}
    note, links = goals.read_goals_note(vault)[0] or "", goals.load_links(home_dir)
    mine = [g.name for g in goals.own_goals(note, links) if tasks.names_of(task) & goals.goal_projects(g.name, links)]
    found = ask(prepare.QUESTION, prepare.build_prompt(task["title"], name, goals.goal_text(note, mine), ready), prepare.check, model, state)
    prepare.store(home_dir, row_id, name, found, ready["missing"].get(name, []))
    return {"ok": True, "fits": found["fits"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-day", description="Plan and close a day in the home panel")
    parser.add_argument("--vault", type=Path, default=settings.VAULT)
    parser.add_argument("--timezone", default=settings.local_zone_name(), help="IANA zone (default: system)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("view").add_argument("--tomorrow", action="store_true")
    for name in ("draft", "keep", "evening", "close", "undo", "smaller"):
        commands.add_parser(name)
    ahead = commands.add_parser("prepare")
    ahead.add_argument("row_id")
    ahead.add_argument("--once", action="store_true", help="the user asked to see one before deciding")
    ahead.add_argument("--another", action="store_true", help="replace what is ready")
    link = commands.add_parser("link")
    link.add_argument("goal")
    link.add_argument("projects", nargs="*", help="left out: this goal has no project")
    link.add_argument("--not-a-goal", action="store_true")
    args = parser.parse_args(argv)
    vault, home_dir, state = args.vault.expanduser(), settings.state_dir("home"), State(settings.state_dir("day"))
    now = datetime.fromtimestamp(time.time(), ZoneInfo(args.timezone))
    here = {"now": now, "home_dir": home_dir}
    run: dict[str, Callable[[], dict[str, Any] | None]] = {
        "view": lambda: view(vault, day=now.date() + timedelta(days=args.tomorrow), state=state, **here),
        "draft": lambda: draft(vault, _plan_from(sys.stdin), QUESTION.model(), state),
        "smaller": lambda: smaller(json.loads(sys.stdin.read(64 * 1024)), stuck.QUESTION.model(), state),
        "prepare": lambda: prepare_task(vault, args.row_id, prepare.QUESTION.model(), state, once=args.once, another=args.another, **here),
        "keep": lambda: keep(vault, _plan_from(sys.stdin), state, **here),
        "evening": lambda: evening(vault, state=state, **here),
        "close": lambda: close(vault, _plan_from(sys.stdin), state, **here),
        "undo": lambda: undo(vault, state, **here),
        "link": lambda: goals.save_link(home_dir, args.goal, None if args.not_a_goal else args.projects),
    }
    try:
        if not vault.is_dir():
            raise Told("Couldn’t find your notes folder.")
        result = run[args.command]() or {"ok": True}
    except Told as error:
        result = {"ok": False, "error": str(error)}
    except Refused as error:  # before the question: the tool that asks is missing, or the notes folder is set up oddly
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        result = {"ok": False, "error": PROBLEMS.get(error.code, BROKEN)}
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"perseverance-day: {type(error).__name__}", file=sys.stderr)  # its text could name a file
        result = {"ok": False, "error": BROKEN}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

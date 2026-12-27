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
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import catch, home, prepare, resume, stuck, today
from .io_utils import atomic_write_json
from .planning import (_TITLE_BAD, CodexModel, PlanningUnavailable, TaskProposal, create_task, local_zone_name,
                       read_goals_note, render_task, tasks_folder)
from .planning_cli import DEFAULT_VAULT
from .tasknotes_reader import read_tasknotes_snapshot

FIRST, LAST = 7 * 60, 22 * 60 + 45  # the hours the landscape shows
STEP = 15
MAX_SUGGESTIONS = 3
MAX_LOOSE = 40
DAILY_CALLS = 40
MODEL = catch.MODEL
UNKNOWN_LENGTH = 30  # what an item without a length takes up when looking for free time
MAX_NOTE = 1024 * 1024
FIELDS = {"scheduled": "scheduled", "timeEstimate": "timeEstimate", "dateModified": "dateModified", "status": "status",
          "completedDate": "completedDate"}

INSTRUCTIONS = """\
You are the Council: a small circle of scientists and engineers who want one person to become capable and to live \
well. You speak with one voice: warm, exact and direct. You never flatter.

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

PROBLEMS = {
    "model_usage_limit": "ChatGPT’s usage limit is reached, so there are no suggestions. You can plan without them.",
    "model_not_logged_in": "ChatGPT is logged out. Run “codex login” in a terminal. You can plan without it.",
    "model_network_error": "No connection to ChatGPT, so there are no suggestions. Your own things are here.",
}
NO_ANSWER = "No suggestions came back. You can try again, or plan without them."


class DayError(Exception):
    """A refusal whose message is shown to the user."""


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

    def _read(self, name: str) -> dict[str, Any]:
        try:
            value = json.loads((self.folder / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    def _write(self, name: str, value: dict[str, Any]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.folder, 0o700)
        path = self.folder / name
        if not path.exists():
            path.touch(mode=0o600)
        atomic_write_json(path, value)

    def days(self, what: str) -> list[str]:
        """The days that were "kept" or "closed"."""
        return [d for d in self._read("days.json").get(what, []) if isinstance(d, str)]

    def mark(self, what: str, day: str, on: bool = True) -> None:
        days = [d for d in self.days(what) if d != day] + [day] * on
        self._write("days.json", {**self._read("days.json"), what: days[-400:]})

    def count_call(self, limit: str = "{} drafts today is the limit. You can plan without them.") -> None:
        value, day = self._read("days.json"), date.today().isoformat()
        calls = value.get("calls", 0) if value.get("calls_day") == day else 0
        if calls >= DAILY_CALLS:
            raise DayError(limit.format(DAILY_CALLS))
        self._write("days.json", {**value, "calls_day": day, "calls": calls + 1})

    def journal(self) -> dict[str, Any]:
        return self._read("undo.json")

    def set_journal(self, value: dict[str, Any]) -> None:
        self._write("undo.json", value)


# --- The day as it is ------------------------------------------------------------

def _revision(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(vault: Path, now: datetime) -> tuple[dict[str, Any], list[dict[str, Any]], Any]:
    """The snapshot, its tasks, and a function that makes a row for the panel."""
    snapshot = read_tasknotes_snapshot(vault, as_of_epoch=int(now.timestamp()), timezone_name=str(now.tzinfo))
    if not snapshot["complete"]:
        raise DayError(home.INCOMPLETE_MESSAGE)
    tasks = [t for t in snapshot["tasks"] if isinstance(t.get("path"), str)]
    by_row = {home.task_row_id(t): t for t in tasks}

    def row(id: str, **more: Any) -> dict[str, Any]:
        task = by_row.get(id)
        note = today.resolve_note(vault, id.partition(":")[2])
        fixed = task is None or note is None or bool(task.get("recurrence"))
        return {"id": id, "rev": "" if fixed else _revision(note), "fixed": fixed, "dur": home._estimate(task),
                "dated": bool(task and task.get("scheduled")), "projects": home._projects(task) if task else [],
                "due": str(task.get("due") or "")[:10] if task else "", **more}
    return snapshot, tasks, row


def _items(tasks: list[dict[str, Any]], snapshot: dict[str, Any], row: Any, zone: ZoneInfo, day: date) -> list[dict[str, Any]]:
    return [row(r["id"], title=r["title"], project=r["project"], at="" if r["time"] == "—" else r["time"],
                dur=r["estimate"], done=r["status"] == "done")
            for r in home._today_rows(tasks, snapshot, zone, day, set())]


def _loose(tasks: list[dict[str, Any]], row: Any, zone: ZoneInfo, day: date, home_dir: Path) -> list[dict[str, Any]]:
    """Unfinished things from before this day, and those without a day."""
    rows = [row(r["id"], title=r["title"], project=r["project"], since=r["carried_from"] or "")
            for r, _ in home._loose_rows(tasks, zone, day, home.load_let_go(home_dir))]
    return [r for r in rows if not r["fixed"]][:MAX_LOOSE]


def view(vault: Path, *, now: datetime, day: date, state: State, home_dir: Path) -> dict[str, Any]:
    zone = now.tzinfo
    snapshot, tasks, row = _read(vault, now)
    items = [i for i in _items(tasks, snapshot, row, zone, day) if not i["done"]]
    caught = [{"id": "caught:" + r["id"], "title": r["plan"]["title"], "at": r["plan"]["time"], "wanted": r["plan"]["day"]}
              for r in catch.view(catch.Store(vault), catch.State(state.folder.parent))["rows"]
              if r["state"] == "plan" and not r["clash"] and r["plan"]["day"] in ("", day.isoformat())]
    projects = sorted({p for t in tasks if t.get("archived") is not True for p in home._projects(t)}, key=str.casefold)
    known, links = {p.casefold() for p in projects}, home.load_links(home_dir)
    goals = []
    for goal in home.own_goals(read_goals_note(vault)[0] or "", links):
        names = home.goal_projects(goal.name, links)
        last = home._last_completion(tasks, names, now.date())
        goals.append({"name": goal.name, "projects": home.shown_projects(goal.name, links, projects),
                      "days": (now.date() - last).days if last else None,
                      "ask": goal.name not in links and goal.name.casefold() not in known})
    return {"version": 1, "ok": True, "day": day.isoformat(), "tomorrow": day > now.date(),
            "now": now.hour * 60 + now.minute, "kept": day.isoformat() in state.days("kept"),
            "items": items, "loose": _loose(tasks, row, zone, day, home_dir), "caught": caught,
            "goals": goals, "projects": projects}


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
        raise PlanningUnavailable("model_invalid_output")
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
        title = item.get("title") if isinstance(item.get("title"), str) else ""
        title = " ".join(_TITLE_BAD.sub(" ", title).split())[:80].strip(" .")
        if item.get("ref"):
            source = choices.get(item["ref"])
        elif title and title.casefold() not in titles:
            project = item.get("project") if item.get("project") in plan["projects"] else None
            source = {"id": "new:" + title, "title": title, "project": project}
        else:
            source = None
        if source is None or source["id"] in used or at is None or length is None or not 5 <= length <= 240:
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
                       "why": " ".join(why.split())[:200]})
    say = " ".join(raw["say"].split())[:240]
    if dropped:
        say = "This is what fits." if result else "Nothing I thought of fits this day. That’s fine."
    return {"ok": True, "say": say, "suggestions": sorted(result, key=lambda i: i["at"])}


def draft(vault: Path, plan: dict[str, Any], model: Any, state: State) -> dict[str, Any]:
    state.count_call()
    try:
        return check_draft(model.propose(build_prompt(plan, read_goals_note(vault)[0])), plan)
    except PlanningUnavailable as error:
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        raise DayError(PROBLEMS.get(error.code, NO_ANSWER)) from error


# --- Changing notes ---------------------------------------------------------------

def _settings(vault: Path) -> dict[str, Any]:
    try:
        value = json.loads((vault / ".obsidian/plugins/tasknotes/data.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def field_names(vault: Path) -> dict[str, str]:
    """The frontmatter names TaskNotes is set to use."""
    mapping = _settings(vault).get("fieldMapping")
    mapping = mapping if isinstance(mapping, dict) else {}
    names = {role: mapping.get(role, name) for role, name in FIELDS.items()}
    if not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z_][\w-]*", n) for n in names.values()):
        raise DayError("TaskNotes uses field names I don’t understand. Nothing was changed.")
    return names


def done_status(vault: Path) -> str:
    """The first status TaskNotes counts as completed."""
    statuses = _settings(vault).get("customStatuses")
    if not isinstance(statuses, list):
        return "done"
    found = [s["value"] for s in sorted((s for s in statuses if isinstance(s, dict)), key=lambda s: s.get("order") or 0)
             if s.get("isCompleted") is True and s.get("isSkipped") is not True and isinstance(s.get("value"), str)]
    if not found or not re.fullmatch(r"[\w -]+", found[0]):
        raise DayError("TaskNotes has no “completed” status I understand. Nothing was changed.")
    return found[0]


def edit_note(text: str, changes: dict[str, str | None]) -> str:
    """Change single-line frontmatter values and nothing else. Raises ValueError when that is not certain."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise ValueError("no frontmatter")
    end = next((n for n, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), None)
    if end is None:
        raise ValueError("no frontmatter end")
    newline = "\r\n" if lines[0].endswith("\r\n") else "\n"
    for key, value in changes.items():
        found = [n for n in range(1, end) if re.match(rf"['\"]?{re.escape(key)}['\"]?\s*:", lines[n])]
        if len(found) > 1:
            raise ValueError("repeated field")
        if not found:
            if value is not None:
                lines.insert(end, f"{key}: {value}{newline}")
                end += 1
            continue
        at = found[0]
        old = lines[at].partition(":")[2].strip()
        # A comment, a block or a value that goes on below is not ours to rewrite.
        if not re.fullmatch(r"\"[^\"\\]*\"|'[^']*'|[^\"'#&*!|>{\[%@`][^#]*|", old) or \
                re.match(r"[ \t]+\S|-(\s|$)", lines[at + 1]):
            raise ValueError("unusual field")
        if value is None:
            del lines[at]
            end -= 1
        else:
            quote = old[0] if old[:1] in ("'", '"') and value.startswith('"') else '"'
            lines[at] = f"{key}: {value.replace(chr(34), quote)}{newline}"
    return "".join(lines)


def _read_note(path: Path) -> str:
    data = path.read_bytes()
    if len(data) > MAX_NOTE:
        raise ValueError("too large")
    return data.decode("utf-8")


def _replace(path: Path, text: str) -> None:
    """Whole or not at all, with the note's own permissions. The leading dot hides the unfinished file."""
    descriptor, name = tempfile.mkstemp(prefix=".", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as file:
            os.fchmod(file.fileno(), path.stat().st_mode & 0o777)
            file.write(text.encode("utf-8"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def _same_time(text: str, key: str, scheduled: str | None, zone: ZoneInfo) -> bool:
    """Whether the note already says this, in whatever form."""
    match = re.search(rf"(?m)^{re.escape(key)}[ \t]*:[ \t]*['\"]?([^'\"\r\n]*)", text.partition("\n---")[0])
    current = home._local(match[1].strip(), zone) if match else None
    return current == (home._local(scheduled, zone) if scheduled else None)


def _has(text: str, key: str) -> bool:
    return bool(re.search(rf"(?m)^['\"]?{re.escape(key)}['\"]?\s*:", text.partition("\n---")[0]))


def _change(vault: Path, item: dict[str, Any], names: dict[str, str], fields: Any, now: datetime,
            failed: list[str]) -> dict[str, Any] | None:
    """What to write in one note. `fields` gets its text and returns the new values. A refusal is told in `failed`."""
    note = today.resolve_note(vault, item["id"].partition(":")[2])
    try:
        before = _read_note(note) if note else ""
        if not note or hashlib.sha256(before.encode("utf-8")).hexdigest() != item.get("rev"):
            failed.append(f"“{item['title']}” changed in the meantime, so I left it alone.")
            return None
        if item.get("dated") and not _has(before, names["scheduled"]):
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
            except PlanningUnavailable:
                failed.append(f"You already have a task called “{change['title']}”.")
                continue
        else:
            try:
                current = _read_note(path)
            except (OSError, ValueError):
                current = None
            if current != change["before"]:
                failed.append(f"“{change['title']}” changed in the meantime, so I left it alone.")
                continue
            _replace(path, change["after"])
        made.append(change)
    return made


# --- Keeping ---------------------------------------------------------------------

def keep(vault: Path, plan: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    day = date.fromisoformat(plan["day"])
    if day < now.date():
        raise DayError("That day is over. Open Plan again.")
    names = field_names(vault)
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
            raise DayError("One of the times isn’t valid. Nothing was changed.")
        scheduled = (plan["day"] + (f"T{item['at']}" if item.get("at") else "")) if stays else None
        length = _length(item.get("dur")) if stays else None
        if kind == "caught":
            asked.append((item, plan["day"] + (f"T{item['at'].replace(':', '')}" if item.get("at") else "")))
        elif kind == "new":
            task = TaskProposal(rest, scheduled, length, "none", item.get("project"), "")
            path = f"{tasks_folder(vault)}/{rest}.md"
            if _TITLE_BAD.search(rest) or (vault / path).exists():
                failed.append(f"You already have a task called “{rest}”.")
                continue
            new[path] = task
            changes.append({"path": path, "before": None, "after": render_task(task, created=now), "title": rest})
        elif kind == "task":
            def fields(before: str) -> dict[str, str | None]:
                found: dict[str, str | None] = {}
                if not _same_time(before, names["scheduled"], scheduled, now.tzinfo):
                    found[names["scheduled"]] = f'"{scheduled}"' if scheduled else None
                if length and not re.search(rf"(?m)^{re.escape(names['timeEstimate'])}[ \t]*:[ \t]*{length}[ \t]*\r?$",
                                            before.partition("\n---")[0]):
                    found[names["timeEstimate"]] = str(length)
                return found
            change = _change(vault, item, names, fields, now, failed)
            if change:
                changes.append(change)
        else:
            raise DayError("I don’t know one of these items. Nothing was changed.")
    # The way back is stored before the first note changes, so a crash can be undone too.
    journal = {"day": plan["day"], "what": "kept", "before": plan["day"] in state.days("kept"), "changes": changes, "caught": []}
    state.set_journal(journal)
    made = _write(vault, changes, failed, lambda path: create_task(vault, new[path], created=now))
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
            _replace(path, edit_note(_read_note(path), {names["timeEstimate"]: str(item["dur"])}))
        journal["changes"].append({"path": record["note"], "before": None, "after": _read_note(path), "title": item["title"]})
        journal["caught"].append({"id": id, "note": record["note"]})
        state.set_journal(journal)
        done += 1
    return done


# --- Closing ---------------------------------------------------------------------

def evening(vault: Path, *, now: datetime, state: State, home_dir: Path) -> dict[str, Any]:
    day, zone = resume.closing_day(now), now.tzinfo
    snapshot, tasks, row = _read(vault, now)
    items = _items(tasks, snapshot, row, zone, day)
    shown = {i["id"] for i in items}
    # Finished on this day without having been planned for it.
    items += [row(id, title=str(task["title"]), project=(home._projects(task) or [None])[0], at="", done=True)
              for task in tasks if (id := home.task_row_id(task)) not in shown and task.get("completed") is True
              and task.get("archived") is not True and task.get("completedDate") == day.isoformat()]
    loose = [r for r in _loose(tasks, row, zone, day, home_dir) if r["id"] not in shown]
    left = resume.load(home_dir, now)
    for item in items + loose:
        item["line"] = left["places"].get(item["id"], {"line": ""})["line"]
        item["finished"] = item["id"] in left["finished"]
    after_midnight = now.date() != day
    return {"version": 1, "ok": True, "day": day.isoformat(), "next": (day + timedelta(days=1)).isoformat(),
            "after_midnight": after_midnight, "now": 1440 if after_midnight else now.hour * 60 + now.minute,
            "closed": day.isoformat() in state.days("closed"), "items": items, "loose": loose}


def close(vault: Path, plan: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """Only what the user chose is written; a task without a choice stays as it is."""
    day = resume.closing_day(now)
    if plan["day"] != day.isoformat():
        raise DayError("That day is over. Open this again.")
    names, done, following = field_names(vault), done_status(vault), (day + timedelta(days=1)).isoformat()
    changes: list[dict[str, Any]] = []
    failed: list[str] = []
    for item in plan["items"]:
        choice, at = item.get("choice"), item.get("at") or ""
        if not choice:
            continue
        if choice not in ("done", "tomorrow", "let go") or item.get("fixed") or not item["id"].startswith("task:") or \
                (at and _minutes(at) is None):
            raise DayError("I don’t know one of these items. Nothing was changed.")

        def fields(before: str) -> dict[str, str | None]:
            if choice == "done":
                if not _has(before, names["status"]):
                    raise ValueError("the status is kept under another name")
                return {names["status"]: f'"{done}"', names["completedDate"]: f'"{day}"'}
            return {names["scheduled"]: f'"{following}{"T" + at if at else ""}"' if choice == "tomorrow" else None}
        change = _change(vault, item, names, fields, now, failed)
        if change:
            changes.append({**change, "id": item["id"], "choice": choice, "projects": item.get("projects", [])})
    state.set_journal({"day": plan["day"], "what": "closed", "before": plan["day"] in state.days("closed"),
                       "changes": changes, "caught": [], "resume": resume.snapshot(home_dir, [c["id"] for c in changes], now)})
    made = _write(vault, changes, failed)
    resume.close_day(home_dir, {c["id"]: c["choice"] for c in made},
                     {i["id"]: i["line"] for i in plan["items"] if "line" in i}, now)
    # Let go lasts until the note changes, so undo needs nothing more than the note itself.
    home.remember_let_go(home_dir, {c["id"]: now.isoformat(timespec="milliseconds") for c in made if c["choice"] == "let go"})
    state.mark("closed", plan["day"])
    finished = {p.casefold() for c in made if c["choice"] == "done" for p in c["projects"]}
    links = home.load_links(home_dir)
    return {"ok": True, "changed": len(made), "failed": failed,
            "lit": [g.name for g in home.own_goals(read_goals_note(vault)[0] or "", links)
                    if finished & home.goal_projects(g.name, links)]}


# --- Undo ------------------------------------------------------------------------

def undo(vault: Path, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    journal, failed, gone = state.journal(), [], set()
    if not journal.get("changes") and not journal.get("day"):
        raise DayError("Nothing to undo.")
    for change in journal["changes"]:
        path = vault / change["path"]
        try:
            current = _read_note(path)
        except (OSError, ValueError):
            current = None
        if current == change["after"]:
            if change["before"] is None:
                path.unlink()
                gone.add(change["path"])
            else:
                _replace(path, change["before"])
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
    plan = json.loads(stream.read(MAX_NOTE))
    if not isinstance(plan, dict) or not isinstance(plan.get("items"), list) or not isinstance(plan.get("day"), str):
        raise DayError("I couldn’t read this plan. Nothing was changed.")
    return plan


def smaller(asked: Any, model: Any, state: State) -> dict[str, Any]:
    """One smaller step for the started task, only when the user asked (change 0024). Reads no notes."""
    prompt = stuck.build_prompt(asked)
    state.count_call(stuck.LIMIT)
    try:
        return {"ok": True, "step": stuck.check(model.propose(prompt))}
    except PlanningUnavailable as error:
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        raise DayError(stuck.PROBLEMS.get(error.code, stuck.NO_ANSWER)) from error


def prepare_task(vault: Path, row_id: str, model: Any, state: State, *, now: datetime, home_dir: Path,
                 once: bool = False, another: bool = False) -> dict[str, Any]:
    """Something to say for one task. Only for a language the user said yes to, or `once`, when he asked to see one."""
    _, tasks, _ = _read(vault, now)
    task = next((t for t in tasks if home.task_row_id(t) == row_id and home._open(t)), None)
    projects = home._projects(task) if task else []
    name, ready = prepare.language(projects), prepare.load(home_dir)
    if name is None or not (once or ready["allowed"].get(name) is True):
        raise DayError(home.STALE)
    if row_id in ready["sets"] and not another:
        return {"ok": True, "fits": ready["sets"][row_id]["fits"]}
    note, links = read_goals_note(vault)[0] or "", home.load_links(home_dir)
    mine = {p.casefold() for p in projects}
    goal = prepare.goal_text(note, [g.name for g in home.own_goals(note, links) if mine & home.goal_projects(g.name, links)])
    prompt = prepare.build_prompt(task["title"], name, goal, ready)
    state.count_call(prepare.LIMIT)
    try:
        found = prepare.check(model.propose(prompt))
    except PlanningUnavailable as error:
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        raise DayError(prepare.PROBLEMS.get(error.code, prepare.NO_ANSWER)) from error
    prepare.store(home_dir, row_id, name, found, ready["missing"].get(name, []))
    return {"ok": True, "fits": found["fits"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-day", description="Plan and close a day in the home panel")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--timezone", default=None, help="IANA zone (default: system)")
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
    vault = args.vault.expanduser()
    now = datetime.fromtimestamp(time.time(), ZoneInfo(args.timezone or local_zone_name()))
    base = home.default_state_dir()
    state = State(base.parent / "day")
    try:
        if not vault.is_dir():
            raise DayError("Couldn’t find your notes folder.")
        if args.command == "view":
            result = view(vault, now=now, day=now.date() + timedelta(days=args.tomorrow), state=state, home_dir=base)
        elif args.command == "draft":
            model = CodexModel.from_path(model=os.environ.get("PERSEVERANCE_DAY_MODEL") or MODEL, schema=SCHEMA,
                                         instructions=INSTRUCTIONS, timeout_seconds=120)
            result = draft(vault, _plan_from(sys.stdin), model, state)
        elif args.command == "smaller":
            model = CodexModel.from_path(model=os.environ.get("PERSEVERANCE_DAY_MODEL") or MODEL, schema=stuck.SCHEMA,
                                         instructions=stuck.INSTRUCTIONS, timeout_seconds=60)
            result = smaller(json.loads(sys.stdin.read(64 * 1024)), model, state)
        elif args.command == "prepare":
            model = CodexModel.from_path(model=os.environ.get("PERSEVERANCE_DAY_MODEL") or MODEL, schema=prepare.SCHEMA,
                                         instructions=prepare.INSTRUCTIONS, timeout_seconds=90)
            result = prepare_task(vault, args.row_id, model, state, now=now, home_dir=base, once=args.once, another=args.another)
        elif args.command == "keep":
            result = keep(vault, _plan_from(sys.stdin), state, now=now, home_dir=base)
        elif args.command == "evening":
            result = evening(vault, now=now, state=state, home_dir=base)
        elif args.command == "close":
            result = close(vault, _plan_from(sys.stdin), state, now=now, home_dir=base)
        elif args.command == "undo":
            result = undo(vault, state, now=now, home_dir=base)
        else:
            home.save_link(base, args.goal, None if args.not_a_goal else args.projects)
            result = {"ok": True}
    except (DayError, OSError, ValueError, KeyError, TypeError, PlanningUnavailable) as error:
        # Only our own messages are shown; a system error could name a file.
        if not isinstance(error, DayError):
            print(f"perseverance-day: {getattr(error, 'code', type(error).__name__)}", file=sys.stderr)
        told = str(error) if isinstance(error, DayError) else "Something went wrong with your notes. Undo puts back what changed."
        result = {"ok": False, "error": told}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

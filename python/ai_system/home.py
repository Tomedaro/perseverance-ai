"""Home panel engine (change 0014, ADR 0013): one JSON view of home, and the panel's actions.

The Quickshell panel only renders what `perseverance-home view` prints and asks this module to
run actions. Everything is read through the pinned TaskNotes reader plus the user's goals note;
the vault is never written, no model provider is started, and the only state is a private list of
loose ends the user let go. Recency comes only from completions recorded in TaskNotes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping
from zoneinfo import ZoneInfo

from . import prepare, resume, today
from .current_situation import build_tasknotes_situation
from .io_utils import atomic_write_json
from .planning import GOALS_NOTE, MAX_GOALS_BYTES, local_zone_name, read_goals_note
from .reminders import marked_days
from .tasknotes_reader import TaskNotesReadPolicy, read_tasknotes_snapshot

VIEW_VERSION = 1
MAX_TODAY_ROWS = 8
MAX_LOOSE_ROWS = 8
MAX_GOALS = 6
MAX_MILESTONES = 8
MAX_NAME = 80
MAX_MILESTONE_TEXT = 120
LET_GO_VERSION = 1
MAX_LET_GO = 500
MAX_LET_GO_BYTES = 128 * 1024
SETTLE_PASSES = 12  # one per second after Start; see today.Session.settle
INCOMPLETE_MESSAGE = "Couldn't read the full plan."
TOO_MANY_MESSAGE = f"You have more than {TaskNotesReadPolicy.max_records} task notes. Move some old ones out of the vault."
UNSUPPORTED_MESSAGE = "TaskNotes changed its format. Perseverance needs an update to read it."

_HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*\Z")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_MILESTONE = re.compile(r" {0,3}[-*+][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*\Z")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def default_state_dir() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return base / "perseverance-ai" / "home"


def _session() -> str | None:
    """Workspace numbers mean something only within one Hyprland session."""
    return os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or None


# --- Small helpers ---------------------------------------------------------------

def _text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value and len(value) <= limit and not _CONTROL.search(value) else None


def _day(value: Any) -> date | None:
    if not isinstance(value, str) or not _DAY.fullmatch(value[:10]):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _local(value: Any, zone: ZoneInfo) -> tuple[date, str | None] | None:
    """A TaskNotes date or datetime as (local day, HH:MM or None for date-only)."""
    if not isinstance(value, str):
        return None
    if _DAY.fullmatch(value):
        day = _day(value)
        return (day, None) if day else None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=zone)
    moment = moment.astimezone(zone)
    return moment.date(), moment.strftime("%H:%M")


def _short_day(day: date) -> str:
    return day.strftime("%a %d %b").upper()


def task_row_id(task: Mapping[str, Any]) -> str:
    return "task:" + str(task["path"])


def _row_id(row: today.Row) -> str:
    return ("task:" if row.open_label == "Open task note" else "note:") + row.target.relative_note


def _projects(task: Mapping[str, Any]) -> list[str]:
    projects = task.get("projects")
    return [p for p in projects if isinstance(p, str)] if isinstance(projects, list) else []


def _estimate(task: Mapping[str, Any] | None) -> int | None:
    value = task.get("timeEstimate") if task else None
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def _open(task: Mapping[str, Any]) -> bool:
    return task.get("archived") is not True and task.get("completed") is not True and task.get("skipped") is not True


# --- Let go (private local state) ------------------------------------------------

def _let_go_file(state_dir: Path) -> Path:
    return Path(state_dir) / "let-go.json"


def load_let_go(state_dir: Path) -> dict[str, str]:
    """Let-go entries: row ID -> the task's dateModified when it was let go. Invalid file: none."""
    try:
        with open(_let_go_file(state_dir), "rb") as stream:
            raw = stream.read(MAX_LET_GO_BYTES + 1)
        if len(raw) > MAX_LET_GO_BYTES:
            return {}
        data = json.loads(raw)
    except (OSError, ValueError, UnicodeError):
        return {}
    if not isinstance(data, dict) or data.get("version") != LET_GO_VERSION or not isinstance(data.get("items"), list):
        return {}
    items: dict[str, str] = {}
    for item in data["items"][-MAX_LET_GO:]:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("modified"), str):
            items[item["id"]] = item["modified"]
    return items


def _save_let_go(state_dir: Path, items: Mapping[str, str]) -> None:
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(folder, 0o700)
    records = [{"id": key, "modified": value} for key, value in items.items()][-MAX_LET_GO:]
    atomic_write_json(_let_go_file(folder), {"version": LET_GO_VERSION, "items": records})
    os.chmod(_let_go_file(folder), 0o600)


def remember_let_go(state_dir: Path, new: Mapping[str, str]) -> None:
    """Adds entries as the latest ones."""
    if new:
        _save_let_go(state_dir, {**{k: v for k, v in load_let_go(state_dir).items() if k not in new}, **new})


# --- Which projects a goal has (private local state, changes 0020 and 0022) ------

def load_links(state_dir: Path) -> dict[str, list[str] | None]:
    """Goal heading -> the projects the user chose; None means the user said it is not a goal."""
    try:
        data = json.loads((Path(state_dir) / "goal-links.json").read_text(encoding="utf-8")[:MAX_LET_GO_BYTES])
    except (OSError, ValueError):
        return {}
    links: dict[str, list[str] | None] = {}
    for name, value in data.items() if isinstance(data, dict) else ():
        if isinstance(value, str):  # written before change 0022: one project, or "" for none
            links[name] = [value] if value else []
        elif value is None or (isinstance(value, list) and all(isinstance(p, str) for p in value)):
            links[name] = value
    return links


def save_link(state_dir: Path, goal: str, projects: list[str] | None) -> None:
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    atomic_write_json(folder / "goal-links.json", {**load_links(folder), goal: projects})
    os.chmod(folder / "goal-links.json", 0o600)


def shown_projects(name: str, links: Mapping[str, list[str] | None], in_use: list[str]) -> list[str]:
    """The same as names to show and to change, also those without an open task: what is not shown would be lost
    with the next change."""
    spelled = {p.casefold(): p for p in in_use}
    if links.get(name) is None:
        return [spelled[name.casefold()]] if name.casefold() in spelled else []
    return sorted({spelled.get(p.casefold(), p) for p in links[name]}, key=str.casefold)


def goal_projects(name: str, links: Mapping[str, list[str] | None]) -> set[str]:
    """The projects whose tasks count for a goal: the chosen ones, else the one with its name."""
    return {p.casefold() for p in links.get(name, [name]) or ()}


# --- Goals note ------------------------------------------------------------------

@dataclass(frozen=True)
class Goal:
    name: str
    milestones: tuple[tuple[str, bool], ...]


def parse_goals(text: str) -> list[Goal]:
    """`## Name` headings and the checkbox lines in each section, outside code fences. The first `#` heading is
    the note's title; everything from a second one on is background, not goals."""
    goals: list[tuple[str, list[tuple[str, bool]]]] = []
    current: list[tuple[str, bool]] | None = None
    fence: str | None = None
    titled = False
    for line in text.splitlines():
        marker = _FENCE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0] * len(marker.group(1))
            elif marker.group(1).startswith(fence):
                fence = None
            continue
        if fence is not None:
            continue
        heading = _HEADING.fullmatch(line)
        if heading:
            current = None
            if len(heading.group(1)) == 1:
                if titled:
                    break
                titled = True
            name = _text(heading.group(2), MAX_NAME)
            if len(heading.group(1)) == 2 and name and len(goals) < MAX_GOALS:
                current = []
                goals.append((name, current))
            continue
        item = _MILESTONE.fullmatch(line)
        if item and current is not None and len(current) < MAX_MILESTONES:
            milestone = _text(item.group(2), MAX_MILESTONE_TEXT)
            if milestone:
                current.append((milestone, item.group(1) != " "))
    return [Goal(name, tuple(items)) for name, items in goals]


def own_goals(text: str, links: Mapping[str, list[str] | None]) -> list[Goal]:
    """The goals of the note, without the headings the user said are not goals."""
    return [goal for goal in parse_goals(text) if links.get(goal.name, []) is not None]


def recency(last: date | None, today_date: date) -> tuple[str, int | None, str]:
    if last is None:
        return "none", None, "no completions yet"
    days = max(0, (today_date - last).days)
    if days == 0:
        return "lit", 0, "lit · today"
    if days == 1:
        return "warm", 1, "warm · yesterday"
    level = "cooling" if days <= 4 else "dim" if days <= 8 else "cold"
    return level, days, f"{level} · {days} days"


def _last_completion(tasks: list[Mapping[str, Any]], wanted: set[str], today_date: date) -> date | None:
    """Latest completion of a task of these projects: completedDate, or a completed recurring instance."""
    latest = None
    for task in tasks:
        if not wanted & {p.casefold() for p in _projects(task)}:
            continue
        days = [_day(task.get("completedDate"))]
        instances = task.get("complete_instances")
        days += [_day(v) for v in instances] if isinstance(instances, list) else []
        for day in days:
            if day is not None and day <= today_date and (latest is None or day > latest):
                latest = day
    return latest


# --- The view --------------------------------------------------------------------

@dataclass
class Home:
    """One read of the vault: the JSON view plus what actions need to act on it."""
    vault: Path
    view: dict[str, Any]
    today_view: today.TodayView
    targets: dict[str, today.Target]  # every row ID shown, and where it opens
    loose: dict[str, str]  # loose-end row ID -> dateModified, for let go
    tasks: dict[str, dict]  # every open task by row ID: what Start and Resume may act on
    kits: Mapping[str, today.Kit]


def _block_minutes(block: Mapping[str, Any]) -> int | None:
    times = [re.fullmatch(r"(\d\d):(\d\d)", str(block.get(key) or "")) for key in ("startTime", "endTime")]
    if not all(times):
        return None
    start, end = (int(t[1]) * 60 + int(t[2]) for t in times)
    return end - start if end > start else None


def _today_rows(tasks: list[dict], snapshot: dict, zone: ZoneInfo, today_date: date,
                current: set[str]) -> list[dict[str, Any]]:
    rows: list[tuple[str, dict[str, Any]]] = []
    by_id = {str(t.get("id") or t["path"]): t for t in tasks}
    for task in tasks:
        if task.get("archived") is True or task.get("skipped") is True or task.get("recurrence"):
            continue
        local = _local(task.get("scheduled"), zone)
        if local is None or local[0] != today_date:
            continue
        rows.append((local[1] or "~", {
            "id": task_row_id(task), "time": local[1] or "—", "title": str(task["title"]),
            "project": (_projects(task) or [None])[0], "estimate": _estimate(task),
            "status": "done" if task.get("completed") is True else "todo"}))
    for entry in snapshot.get("entries", []):
        task = by_id.get(str(entry.get("taskId") or ""))
        if entry.get("type") != "recurring" or entry.get("isSkipped") is True or task is None or task.get("archived") is True:
            continue
        local = _local(entry.get("instanceDate") if entry.get("allDay") else entry.get("start"), zone)
        if local is None or local[0] != today_date:
            continue
        time_of_day = None if entry.get("allDay") else local[1]
        rows.append((time_of_day or "~", {
            "id": task_row_id(task), "time": time_of_day or "—", "title": str(task["title"]),
            "project": (_projects(task) or [None])[0], "estimate": _estimate(task),
            "status": "done" if entry.get("isCompleted") is True else "todo"}))
    for block in snapshot.get("timeblocks", []):
        if _day(block.get("day")) != today_date:
            continue
        start = block.get("startTime") if isinstance(block.get("startTime"), str) else None
        rows.append((start or "~", {"id": "note:" + str(block["path"]), "time": start or "—",
                                    "title": str(block.get("title") or block["path"]), "project": None,
                                    "estimate": _block_minutes(block), "status": "todo"}))
    rows.sort(key=lambda pair: (pair[0], pair[1]["title"].casefold()))
    result, seen = [], set()
    for _, row in rows:
        key = (row["id"], row["time"])
        if key in seen:
            continue
        seen.add(key)
        if row["status"] != "done" and row["id"] in current:
            row["status"] = "current"
        row["action"] = None if row["status"] == "done" else "start" if row["id"].startswith("task:") else "open"
        result.append(row)
    return result


def _loose_rows(tasks: list[dict], zone: ZoneInfo, today_date: date,
                let_go: Mapping[str, str]) -> list[tuple[dict[str, Any], str]]:
    """Open loose ends as (row, dateModified): carried over (latest first), then unscheduled (newest first)."""
    carried, unscheduled = [], []
    for task in sorted(tasks, key=lambda t: str(t["title"]).casefold()):
        if not _open(task) or task.get("recurrence"):
            continue
        modified = task.get("dateModified") if isinstance(task.get("dateModified"), str) else ""
        row_id = task_row_id(task)
        if let_go.get(row_id) == modified:
            continue  # let go; a change to the task in the vault brings it back
        row = {"id": row_id, "title": str(task["title"]), "project": (_projects(task) or [None])[0],
               "estimate": _estimate(task), "carried_from": None, "action": "start"}
        scheduled = task.get("scheduled")
        if scheduled is None:
            unscheduled.append((modified, row, modified))
            continue
        local = _local(scheduled, zone)
        if local is not None and local[0] < today_date:
            row["carried_from"] = _short_day(local[0])
            carried.append((local[0].isoformat() + (local[1] or ""), row, modified))
    carried.sort(key=lambda item: item[0], reverse=True)
    unscheduled.sort(key=lambda item: item[0], reverse=True)
    return [(row, modified) for _, row, modified in carried + unscheduled]


def _scope(task: Mapping[str, Any], kits: Mapping[str, today.Kit]) -> tuple[str, ...]:
    """The projects that "every task of …" means for this task: those of its project's kit, else its first project."""
    for project in _projects(task):
        if project.casefold() in kits:
            return kits[project.casefold()].projects
    return tuple(_projects(task)[:1])


def _kit_view(task: Mapping[str, Any] | None, kits: Mapping[str, today.Kit]) -> dict[str, Any]:
    """What the panel needs to show and change what Start opens; `kit` is None until something was remembered."""
    kit = today.kit_for(task, kits)
    return {"kit": kit and {"labels": [step.label for step in kit.steps], "all": not kit.note, "workspace": kit.workspace},
            "scope": next(iter(_scope(task, kits)), None) if task else None}


def _now_rows(view: today.TodayView, tasks_by_path: Mapping[str, dict]) -> list[dict[str, Any]]:
    rows = list(view.rows)
    if view.state == "today":
        timed = [row for row in rows if row.when != "Today"]
        rows = timed[:1] or rows[:1]
    elif view.state not in ("now", "choose"):
        rows = []
    result = []
    for row in rows:
        task = tasks_by_path.get(row.target.relative_note) if row.open_label == "Open task note" else None
        when = row.when
        if view.state == "today":
            when = "TODAY" if row.when == "Today" else "NEXT " + row.when.split("–")[0]
        result.append({"id": _row_id(row), "title": row.label, "when": when,
                       "project": (_projects(task) or [None])[0] if task else None,
                       "estimate": _estimate(task), "action": "start" if task else "open",
                       "opens": row.kit.opens if row.kit else None})
    return result


def _next_step(wanted: set[str], now_rows: list[dict], today_rows: list[dict], tasks: list[dict],
               loose_rows: list[dict], zone: ZoneInfo, today_date: date) -> dict[str, Any] | None:
    by_id = {task_row_id(t): {p.casefold() for p in _projects(t)} for t in tasks}

    def mine(row: Mapping[str, Any]) -> bool:
        return bool(wanted & by_id.get(row["id"], set()))

    for row in now_rows:
        if mine(row):
            return {"title": row["title"], "when": row["when"].removeprefix("NEXT "), "id": row["id"]}
    for row in today_rows:
        if row["status"] != "done" and mine(row):
            return {"title": row["title"], "when": None if row["time"] == "—" else row["time"], "id": row["id"]}
    future = []
    for task in tasks:
        if not _open(task) or not wanted & {p.casefold() for p in _projects(task)}:
            continue
        local = _local(task.get("scheduled"), zone)
        if local is not None and local[0] > today_date:
            future.append((local[0], local[1] or "", task))
    if future:
        day, _, task = min(future, key=lambda item: (item[0], item[1], str(item[2]["title"])))
        return {"title": str(task["title"]), "when": _short_day(day), "id": task_row_id(task)}
    for row in loose_rows:
        if mine(row):
            return {"title": row["title"], "when": None, "id": row["id"]}
    return None


def build_home(vault: Path, snapshot: dict[str, Any], situation: dict[str, Any], *, as_of_epoch: int,
               timezone_name: str, kits: Mapping[str, today.Kit], let_go: Mapping[str, str],
               goals_text: str | None, links: Mapping[str, list[str] | None] = {},
               places: Mapping[str, Any] | None = None, prepared: Mapping[str, Any] | None = None) -> Home:
    """Pure: the home view from one snapshot, its Current Situation, the goals note and local state."""
    zone = ZoneInfo(timezone_name)
    moment = datetime.fromtimestamp(as_of_epoch, zone)
    today_date = moment.date()
    tasks = [t for t in snapshot.get("tasks", []) if isinstance(t, dict) and isinstance(t.get("path"), str)]
    tasks_by_path = {t["path"]: t for t in tasks}
    tv = today.choose_view(snapshot, situation, as_of_epoch=as_of_epoch, timezone_name=timezone_name, kits=kits)

    now_rows = _now_rows(tv, tasks_by_path)
    state = places or {"on": None, "places": {}, "finished": {}}
    today_all = _today_rows(tasks, snapshot, zone, today_date, {r["id"] for r in now_rows})
    # What was called finished waits for the evening close, not among the loose ends.
    loose_all = [(row, modified) for row, modified in _loose_rows(tasks, zone, today_date, let_go)
                 if row["id"] not in state["finished"]]
    loose_rows = [row for row, _ in loose_all]
    open_tasks = {task_row_id(t): t for t in tasks if _open(t)}
    ready = prepared or {"allowed": {}, "sets": {}}
    for row in now_rows + today_all + loose_rows:
        row["line"] = state["places"].get(row["id"], {"line": ""})["line"]
        row["finished"] = row["id"] in state["finished"]
        row.update(_kit_view(open_tasks.get(row["id"]), kits))
        row["prepare"] = prepare.view(ready, row["id"], _projects(open_tasks.get(row["id"]) or {}))
    cards = {}
    for row_id, task in open_tasks.items():
        if row_id in let_go and let_go[row_id] == (task.get("dateModified") or ""):
            continue
        kit = today.kit_for(task, kits)
        cards[row_id] = {"title": str(task["title"]), "project": (_projects(task) or [None])[0],
                         "repeats": bool(task.get("recurrence")), "opens": kit.opens if kit else None,
                         **_kit_view(task, kits), "prepare": prepare.view(ready, row_id, _projects(task), full=True)}

    warnings = list(tv.warnings)
    goal_rows: list[dict[str, Any]] = []
    if goals_text is not None and len(goals_text.encode("utf-8")) > MAX_GOALS_BYTES:
        warnings.append("goals_note_too_large")
        goals_text = ""
    in_use = sorted({p for t in tasks if t.get("archived") is not True for p in _projects(t)}, key=str.casefold)
    for goal in own_goals(goals_text or "", links):
        wanted = goal_projects(goal.name, links)
        level, days, label = recency(_last_completion(tasks, wanted, today_date), today_date)
        goal_rows.append({
            "name": goal.name, "recency": level, "days": days, "label": label,
            "projects": shown_projects(goal.name, links, in_use),
            "matched": bool(wanted & {p.casefold() for t in tasks for p in _projects(t)}),
            "milestones": [{"text": text, "done": done} for text, done in goal.milestones],
            "next": _next_step(wanted, now_rows, today_all, tasks, loose_rows, zone, today_date)})

    view = {
        "version": VIEW_VERSION,
        "date": moment.strftime("%a %d %b").upper(),
        "clock": moment.strftime("%H:%M"),
        "state": tv.state,
        "now": now_rows,
        "today": {"rows": today_all[:MAX_TODAY_ROWS], "more": max(0, len(today_all) - MAX_TODAY_ROWS)},
        "loose": {"rows": loose_rows[:MAX_LOOSE_ROWS], "more": max(0, len(loose_rows) - MAX_LOOSE_ROWS)},
        "goals": {"note": goals_text is not None, "rows": goal_rows,
                  "projects": sorted({*in_use, *(p for g in goal_rows for p in g["projects"])}, key=str.casefold),
                  "not_goals": [g.name for g in parse_goals(goals_text or "") if links.get(g.name, []) is None]},
        "resume": resume.view(state, cards, moment, _session()),
        "warnings": sorted(set(warnings)),
    }
    if tv.state == "incomplete":
        view["message"] = UNSUPPORTED_MESSAGE if "unsupported_task_type" in warnings else \
            TOO_MANY_MESSAGE if "task_limit" in warnings else INCOMPLETE_MESSAGE

    row_ids = [r["id"] for r in now_rows + today_all + loose_rows] + \
        [g["next"]["id"] for g in goal_rows if g["next"] and g["next"]["id"]] + \
        [card["id"] for card in view["resume"].values() if card]
    targets = {row_id: today.Target(row_id.partition(":")[2]) for row_id in row_ids}
    return Home(Path(vault), view, tv, targets, {row["id"]: modified for row, modified in loose_all}, open_tasks, kits)


def read_home(vault: Path, *, as_of_epoch: int, timezone_name: str, kit_dir: Path, state_dir: Path,
              read_policy: TaskNotesReadPolicy = TaskNotesReadPolicy()) -> Home:
    vault = Path(vault)
    snapshot = read_tasknotes_snapshot(vault, as_of_epoch=as_of_epoch, timezone_name=timezone_name,
                                       policy=read_policy)
    situation = build_tasknotes_situation(vault, as_of_epoch=as_of_epoch, timezone_name=timezone_name,
                                          read_policy=read_policy, snapshot=snapshot)
    goals_text, _ = read_goals_note(vault)
    now = datetime.fromtimestamp(as_of_epoch, ZoneInfo(timezone_name))
    found = build_home(vault, snapshot, situation, as_of_epoch=as_of_epoch, timezone_name=timezone_name,
                       kits=today.load_kits(kit_dir), let_go=load_let_go(state_dir), goals_text=goals_text,
                       links=load_links(state_dir), places=resume.load(state_dir, now), prepared=prepare.load(state_dir))
    found.view["closed"] = resume.closing_day(now).isoformat() in marked_days(Path(state_dir).parent, "closed")
    return found


# --- Actions ---------------------------------------------------------------------

class ActionError(Exception):
    """A refused action; its message is shown to the user."""


STALE = "That item changed; the panel will refresh."
NOTHING = today.Kit((), ())  # a task without a Start kit still gets a fresh workspace


def _started(home: Home, row_id: str) -> tuple[today.Kit, today.TodayView]:
    """The kit of any open task, and the one-row view that Session runs it from."""
    task = home.tasks.get(row_id)
    if task is None:
        raise ActionError(STALE)
    kit = today.kit_for(task, home.kits) or NOTHING
    row = today.Row(str(task["title"]), "", today.Target(task["path"]), "Open task note", kit)
    return kit, today.TodayView("now", (row,), 0, ())


def _start_line(kit: today.Kit, result: today.StartResult) -> dict[str, Any]:
    return {"ok": True, "ran": result.ran,
            "failed": [{"index": kit.steps.index(step), "label": step.label} for step in result.failed],
            "workspace_failed": result.workspace_failed}


def start(home: Home, row_id: str, *, desktop: today.Desktop, state_dir: Path, now: datetime,
          emit: Callable[[dict], None], sleep: Callable[[float], None] = time.sleep) -> None:
    kit, view = _started(home, row_id)
    on = resume.load(state_dir, now)["on"]
    if on and on["id"] == row_id and 0 <= now.timestamp() - on["at"] < today.START_GUARD_SECONDS:  # a repeated press
        emit({"ok": True, "ran": False, "failed": [], "workspace_failed": False})
        return
    resume.begin(state_dir, row_id, now)
    session = today.Session(home.vault, view, _launch, desktop=desktop)
    result = session.start(0)
    resume.set_workspace(state_dir, row_id, session.workspace, _session())
    emit(_start_line(kit, result))
    _settle(session, kit, sleep)


def retry(home: Home, row_id: str, indexes: list[int], *, desktop: today.Desktop,
          emit: Callable[[dict], None], sleep: Callable[[float], None] = time.sleep) -> None:
    kit, view = _started(home, row_id)
    if not indexes or any(not 0 <= i < len(kit.steps) for i in indexes):
        raise ActionError("Nothing to retry.")
    try:
        workspace = desktop.active_workspace()
    except RuntimeError:
        workspace = None
    session = today.Session(home.vault, view, _launch, desktop=desktop)
    steps = tuple(kit.steps[i] for i in sorted(set(indexes)))
    emit(_start_line(kit, session.retry(0, steps, workspace)))
    _settle(session, kit, sleep)


def back(state_dir: Path, *, now: datetime, desktop: Any) -> None:
    """To the workspace where the started task was begun."""
    on = resume.load(state_dir, now)["on"]
    if not on or not on["workspace"] or on["session"] != _session():
        raise ActionError(STALE)
    desktop.go_to(on["workspace"])


# --- What Start opens (change 0024) ------------------------------------------------

def open_apps(state_dir: Path, *, now: datetime, desktop: Any, apps: Mapping[str, today.DesktopApp]) -> list[dict[str, str]]:
    """The applications on the started task's workspace, once, as the user stops. Looking never gets in the way of stopping."""
    on = resume.load(state_dir, now)["on"]
    if not on or not on["workspace"] or on["session"] != _session():
        return []
    try:
        classes = desktop.classes_on(on["workspace"])
    except RuntimeError:
        return []
    return [{"id": app.app_id, "name": app.name} for app in today.apps_of_classes(classes, apps)]


def remember(home: Home, row_id: str, keep: list[Any], for_all: bool, *, workspace: int = 0, kit_dir: Path,
             apps: Mapping[str, today.DesktopApp], now: datetime) -> list[str]:
    """Store what Start opens. `keep`: "step:N" of the present kit, "app:ID" or "page:URL"; nothing means open nothing.

    `workspace`: the user's own number, or 0 for a fresh one.
    """
    task = home.tasks.get(row_id)
    if task is None:
        raise ActionError(STALE)
    old = today.kit_for(task, home.kits) or NOTHING
    steps: dict[tuple[str, str], today.Step] = {}
    for key in keep:
        kind, _, value = str(key).partition(":")
        if kind == "step" and value.isdecimal() and int(value) < len(old.steps):
            step = old.steps[int(value)]
        elif kind == "app" and value in apps:
            step = today.Step("app", value, apps[value].name)
        elif kind == "page" and today._https(value):
            step = today.Step("link", value, today.urlsplit(value).hostname.removeprefix("www.")[:today.MAX_KIT_NAME])
        else:
            raise ActionError("That page needs an https address." if kind == "page" else STALE)
        steps.setdefault((step.kind, step.target), step)
    if len(steps) > today.MAX_KIT_STEPS:
        raise ActionError(f"START opens up to {today.MAX_KIT_STEPS} things. Leave one out.")
    projects = _scope(task, home.kits) if for_all else ()
    if for_all and (not projects or None in map(today._safe_name, projects)):
        raise ActionError("This task has no project I can use. Choose only this one.")
    if type(workspace) is not int or not 0 <= workspace <= today.MAX_WORKSPACE:
        raise ActionError(STALE)
    kit = today.Kit(projects, tuple(steps.values()), "" if for_all else task["path"], workspace)
    today.save_kit(kit_dir, kit, now=now, forget_note=task["path"])
    return [step.label for step in kit.steps if step.kind != "hint"]


def _settle(session: today.Session, kit: today.Kit, sleep: Callable[[float], None]) -> None:
    for _ in range(SETTLE_PASSES if kit.steps else 0):
        sleep(1)
        session.settle()


def _launch(uri: str) -> None:
    from .desktop import launch_uri
    launch_uri(uri)


def open_row(home: Home, row_id: str, launch: Callable[[str], None]) -> None:
    target = home.targets.get(row_id)
    if target is None:
        raise ActionError(STALE)
    launch(today.target_uri(home.vault, target))


def open_goals(vault: Path, name: str | None, launch: Callable[[str], None]) -> None:
    note = today.resolve_note(vault, GOALS_NOTE)
    if note is None:
        raise ActionError("There is no goals note yet; Plan can write one.")
    heading = None
    if name:
        if name not in today.note_headings(note):
            raise ActionError(f"Goals.md has no heading “{name}”.")
        heading = name
    launch(today.target_uri(vault, today.Target(GOALS_NOTE, heading)))


def let_go(home: Home, row_id: str, state_dir: Path) -> None:
    if row_id not in home.loose:
        raise ActionError(STALE)
    remember_let_go(state_dir, {row_id: home.loose[row_id]})


def undo_let_go(row_id: str, state_dir: Path) -> None:
    items = load_let_go(state_dir)
    if items.pop(row_id, None) is None:
        raise ActionError("Nothing to undo.")
    _save_let_go(state_dir, items)


# --- Command line ----------------------------------------------------------------

def _emit(data: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    from .planning_cli import DEFAULT_VAULT

    parser = argparse.ArgumentParser(prog="perseverance-home", description="Home panel engine (change 0014)")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--timezone", default=None, help="IANA zone (default: system)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("view")
    for name in ("start", "open", "let-go", "undo-let-go", "line", "forget", "remember"):
        sub.add_parser(name).add_argument("row_id")
    # On standard input: `stop` and `line` read {"line": …}, `remember` {"keep": […], "all": …}.
    for name in ("back", "stop", "finish", "undo-place", "apps"):
        sub.add_parser(name)
    for name in ("stop", "finish"):
        sub.choices[name].add_argument("--look", action="store_true", help="also name the open applications")
    # What was prepared (change 0027). `said` reads {"missing": …} on standard input.
    allow = sub.add_parser("allow")
    allow.add_argument("language")
    allow.add_argument("answer", choices=("yes", "no"))
    for name in ("said", "put-away"):
        sub.add_parser(name).add_argument("row_id")
    again = sub.add_parser("retry")
    again.add_argument("row_id")
    again.add_argument("indexes", type=int, nargs="+")
    sub.add_parser("open-goals").add_argument("name", nargs="?")
    args = parser.parse_args(argv)

    vault, zone = args.vault.expanduser(), args.timezone or local_zone_name()
    state_dir, now = default_state_dir(), datetime.fromtimestamp(time.time(), ZoneInfo(zone))
    try:
        if args.command == "open-goals":
            open_goals(vault, args.name, _launch)
            _emit({"ok": True})
            return 0
        if args.command == "undo-let-go":
            undo_let_go(args.row_id, state_dir)
            _emit({"ok": True})
            return 0
        if args.command == "apps":
            found = sorted(today.installed_apps().values(), key=lambda app: app.name.casefold())
            _emit({"ok": True, "apps": [{"id": app.app_id, "name": app.name} for app in found]})
            return 0
        if args.command in ("allow", "said"):
            done = prepare.allow(state_dir, args.language, args.answer == "yes") if args.command == "allow" else \
                prepare.said(state_dir, args.row_id, json.loads(sys.stdin.read(64 * 1024))["missing"])
            _emit({"ok": True} if done else {"ok": False, "error": STALE})
            return 0
        if args.command == "put-away":
            times = prepare.put_away(state_dir, args.row_id)
            _emit({"ok": True, "times": times} if times else {"ok": False, "error": STALE})
            return 0
        seen = {}
        if getattr(args, "look", False):
            from .desktop import HyprDesktop
            seen = {"apps": open_apps(state_dir, now=now, desktop=HyprDesktop(), apps=today.installed_apps())}
        if args.command in ("stop", "line", "forget", "undo-place"):
            line = json.loads(sys.stdin.read(64 * 1024))["line"] if args.command in ("stop", "line") else ""
            done = resume.stop(state_dir, line, now) if args.command == "stop" else \
                resume.change_line(state_dir, args.row_id, line, now) if args.command == "line" else \
                resume.forget(state_dir, args.row_id, now) if args.command == "forget" else resume.undo(state_dir)
            _emit({"ok": True, **seen} if done else {"ok": False, "error": STALE})
            return 0
        if args.command == "back":
            from .desktop import HyprDesktop
            back(state_dir, now=now, desktop=HyprDesktop())
            _emit({"ok": True})
            return 0
        home = read_home(vault, as_of_epoch=int(now.timestamp()), timezone_name=zone,
                         kit_dir=today.default_state_dir(), state_dir=state_dir)
        if args.command == "view":
            _emit(home.view)
        elif args.command == "open":
            open_row(home, args.row_id, _launch)
            _emit({"ok": True})
        elif args.command == "let-go":
            let_go(home, args.row_id, state_dir)
            _emit({"ok": True})
        elif args.command == "finish":
            on = home.view["resume"]["on"]
            if not on:
                raise ActionError(STALE)
            resume.finish(state_dir, now, repeats=on["repeats"])
            _emit({"ok": True, **seen})
        elif args.command == "remember":
            chosen = json.loads(sys.stdin.read(64 * 1024))
            _emit({"ok": True, "opens": remember(home, args.row_id, chosen["keep"], chosen["all"] is True, now=now,
                                                 workspace=chosen["workspace"], kit_dir=today.default_state_dir(),
                                                 apps=today.installed_apps())})
        else:
            from .desktop import HyprDesktop
            if args.command == "start":
                start(home, args.row_id, desktop=HyprDesktop(), state_dir=state_dir, now=now, emit=_emit)
            else:
                retry(home, args.row_id, args.indexes, desktop=HyprDesktop(), emit=_emit)
    except ActionError as error:
        _emit({"ok": False, "error": str(error)})
    except (RuntimeError, OSError) as error:
        _emit({"ok": False, "error": f"Couldn't do that: {error}"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

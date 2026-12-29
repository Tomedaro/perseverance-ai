"""Home panel engine (change 0014, ADR 0013): one JSON view of home, and the panel's actions.

The Quickshell panel only renders what `perseverance-home view` prints and asks this module to run actions. Of the
vault only a change to one task writes (change.py), apart from the plan for the phone in a folder of its own, and no model is started. Recency comes only from completions recorded in TaskNotes.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping
from zoneinfo import ZoneInfo

from . import aloud, catch, change, goals, kits, model, past, pause, phone, prepare, resume, settings, tasks, today
from .files import Told, read_json, write_state
from .notes import Target, note_headings, resolve_note, target_uri
from .reminders import mark_planned, planned_days
from .start import Desktop, Session
from .tasknotes_reader import MAX_TASKS, read_snapshot

SMALL = 15  # minutes: what a tired evening still holds
MAX_ROWS = 500  # of one list: the panel shows all of them, in parts
SETTLE_PASSES = 12  # one per second after Start; see start.Session.settle
START_GUARD_SECONDS = 10  # a second press on START within these does nothing
INCOMPLETE_MESSAGE = "Couldn't read the full plan."
TOO_MANY_MESSAGE = f"You have more than {MAX_TASKS} task notes. Move some old ones out of the vault."
UNSUPPORTED_MESSAGE = "TaskNotes changed its format. Perseverance needs an update to read it."
STALE = "That item changed; the panel will refresh."


def _session() -> str | None:
    """Workspace numbers mean something only within one Hyprland session."""
    return os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or None


def named(paths: list[str]) -> str:
    """The notes the user should look at."""
    titles = [f"“{PurePosixPath(path).stem}”" for path in paths]
    return ", ".join(titles[:2]) + (f" and {len(titles) - 2} more" if len(titles) > 2 else "")


def why_incomplete(snapshot: Mapping[str, Any]) -> str:
    if "unsupported_task_type" in snapshot["warnings"]:
        return UNSUPPORTED_MESSAGE
    if "task_limit" in snapshot["warnings"]:
        return TOO_MANY_MESSAGE
    return INCOMPLETE_MESSAGE + (f" Look at {named(snapshot['odd'])} in Obsidian." if snapshot.get("odd") else "")


# --- The view --------------------------------------------------------------------

@dataclass(frozen=True)
class Local:
    """The panel's own state, as far as home shows it."""
    kits: Mapping[str, kits.Kit]
    links: Mapping[str, list[str] | None]
    left: Mapping[str, Any]
    prepared: Mapping[str, Any]

    @classmethod
    def read(cls, kit_dir: Path, state_dir: Path, now: datetime) -> Local:
        return cls(kits.load_kits(kit_dir), goals.load_links(state_dir),
                   resume.load(state_dir, now), prepare.load(state_dir))


@dataclass(frozen=True)
class Home:
    """One read of the vault: the JSON view plus what actions need to act on it."""
    vault: Path
    view: dict[str, Any]
    notes: Mapping[str, str]  # every row ID shown, and its note
    tasks: Mapping[str, dict[str, Any]]  # every open task by row ID: what may be started and changed
    known: Mapping[str, dict[str, Any]]  # finished ones too: what START opens can still be learned from one
    kits: Mapping[str, kits.Kit]


def _scope(task: Mapping[str, Any], known: Mapping[str, kits.Kit]) -> tuple[str, ...]:
    """The projects that "every task of …" means for this task: those of its project's kit, else its first project."""
    of_kit = (known[p.casefold()].projects for p in tasks.projects_of(task) if p.casefold() in known)
    return next(of_kit, tuple(tasks.projects_of(task)[:1]))


def _with_local(row: dict[str, Any], task: Mapping[str, Any] | None, local: Local, *, full: bool = False) -> dict[str, Any]:
    """A row with what the panel remembers about its task. `kit` is None until something was remembered to open."""
    kit = kits.kit_for(task, local.kits)
    return {**row, "opens": kit.opens if kit else None,
            "kit": kit and {"labels": [step.label for step in kit.steps], "all": not kit.note, "workspace": kit.workspace},
            "scope": next(iter(_scope(task, local.kits)), None) if task else None,
            "prepare": prepare.view(local.prepared, task, full=full),
            **({} if full else {"line": local.left["places"].get(row["id"], {"line": ""})["line"],
                                "repeats": bool(task and task.get("recurrence"))})}


def _now_rows(view: today.TodayView) -> list[dict[str, Any]]:
    """What the big card shows. When nothing is planned for now: the next thing with a time, else one of today's."""
    rows = view.rows
    if view.state == "today":
        rows = ([row for row in rows if row.when] or rows)[:1]
    return [{"id": ("task:" if row.task else "note:") + row.path, "title": row.label,
             "when": row.when if view.state != "today" else "NEXT " + row.when.split("–")[0] if row.when else "TODAY",
             "project": tasks.first_project(row.task), "estimate": tasks.estimate(row.task),
             "action": "start" if row.task else "open"} for row in rows]


def _next_step(wanted: set[str], now_rows: list[dict], today_rows: list[dict], everything: list[dict],
               loose_rows: list[dict], now: datetime) -> dict[str, Any] | None:
    """The first thing for these projects: now, later today, on another day, or among the loose ends."""
    mine = {tasks.row_id(t) for t in everything if wanted & tasks.names_of(t)}
    ahead = []
    for task in everything:
        when = tasks.local_time(task.get("scheduled"), now.tzinfo)
        if tasks.is_open(task) and when and when[0] > now.date():
            ahead.append((when, task["title"], task))
    found = [(row["title"], row["when"].removeprefix("NEXT "), row["id"]) for row in now_rows]
    found += [(row["title"], None if row["time"] == "—" else row["time"], row["id"]) for row in today_rows if row["status"] != "done"]
    found += [(title, tasks.short_day(when[0]), tasks.row_id(task)) for when, title, task in sorted(ahead, key=lambda a: a[:2])]
    found += [(row["title"], None, row["id"]) for row in loose_rows]
    return next(({"title": title, "when": when, "id": id} for title, when, id in found if id in mine), None)


def _goal_rows(text: str, links: Mapping[str, list[str] | None], snapshot: Mapping[str, Any], now: datetime,
               next_step: Callable[[set[str]], dict[str, Any] | None]) -> list[dict[str, Any]]:
    in_use, everywhere = tasks.projects_in_use(snapshot["tasks"]), {p for t in snapshot["tasks"] for p in tasks.names_of(t)}
    rows = []
    open_tasks = [(tasks.local_time(t.get("scheduled"), now.tzinfo), t) for t in snapshot["tasks"] if tasks.is_open(t)]
    open_tasks.sort(key=lambda pair: (pair[0] is None, pair[0] or (), pair[1]["title"].casefold()))
    for goal in goals.own_goals(text, links):
        wanted = goals.goal_projects(goal.name, links)
        level, days, label = goals.recency(tasks.last_completion(snapshot["tasks"], wanted, now.date()), now.date())
        under = [{"id": tasks.row_id(t), "title": t["title"], "repeats": bool(t.get("recurrence")), "when": " ".join(filter(None, (tasks.short_day(when[0]), when[1]))) if when else ""}
                 for when, t in open_tasks if wanted & tasks.names_of(t)]
        rows.append({"name": goal.name, "tasks": under[:MAX_ROWS], "open": len(under), "recency": level, "days": days, "label": label,
                     "projects": goals.shown_projects(goal.name, links, in_use), "matched": bool(wanted & everywhere),
                     "milestones": [{"text": words, "done": done} for words, done in goal.milestones], "next": next_step(wanted)})
    return rows


def _small(today_rows: list[dict[str, Any]], loose_rows: list[dict[str, Any]], open_tasks: Mapping[str, dict[str, Any]],
           goal_projects: list[set[str]]) -> list[dict[str, Any]]:
    """What to offer someone tired, best first: what is known to be short, then what serves a goal, in the order of the
    goals. `whole` is False for a task that is not known to be short: five minutes of it are offered."""
    def order(row: dict[str, Any]) -> tuple[bool, int, int]:
        mine, length = tasks.names_of(open_tasks[row["id"]]), row["estimate"] or 0
        return not 0 < length <= SMALL, next((n for n, wanted in enumerate(goal_projects) if wanted & mine), len(goal_projects)), length

    rows = [row for row in today_rows + loose_rows if row["id"] in open_tasks and row.get("status") != "done"]
    return [{"id": row["id"], "whole": not order(row)[0]} for row in sorted(rows, key=order)][:MAX_ROWS]


def build_home(vault: Path, snapshot: Mapping[str, Any], now: datetime, local: Local, goals_text: str | None) -> Home:
    """Pure: the home view from one snapshot, the goals note and local state."""
    found = today.choose_view(snapshot, now, local.kits)
    open_tasks = {tasks.row_id(t): t for t in snapshot["tasks"] if tasks.is_open(t)}

    now_rows = _now_rows(found)
    today_rows = tasks.today_rows(snapshot, now.tzinfo, now.date(), {row["id"] for row in now_rows})
    now_rows, today_rows, loose_rows, ahead_rows = (
        [_with_local(row, open_tasks.get(row["id"]), local) for row in rows] for rows in
        (now_rows, today_rows, tasks.loose_rows(snapshot, now.tzinfo, now.date()), tasks.ahead_rows(snapshot, now.tzinfo, now.date())))
    cards = {id: _with_local({"title": task["title"], "project": tasks.first_project(task), "repeats": bool(task.get("recurrence"))},
                             task, local, full=True)
             for id, task in open_tasks.items()}

    too_large = goals_text is not None and len(goals_text.encode()) > goals.MAX_GOALS_BYTES
    text = "" if too_large else goals_text or ""
    goal_rows = _goal_rows(text, local.links, snapshot, now,
                           lambda wanted: _next_step(wanted, now_rows, today_rows, snapshot["tasks"], loose_rows, now))
    view = {
        "version": 1, "day": now.date().isoformat(), "date": tasks.short_day(now.date()), "clock": f"{now:%H:%M}", "state": found.state,
        "hours": settings.HOURS, "most": settings.THINGS, "pause_sites": settings.PAUSE_SITES,
        "now": now_rows,
        "today": today_rows[:MAX_ROWS],
        "loose": loose_rows[:MAX_ROWS], "ahead": ahead_rows[:MAX_ROWS],
        "goals": {"note": goals_text is not None, "rows": goal_rows,
                  "projects": sorted({*tasks.projects_in_use(snapshot["tasks"]), *(p for g in goal_rows for p in g["projects"])}, key=str.casefold),
                  "not_goals": [g.name for g in goals.parse_goals(text) if local.links.get(g.name, []) is None]},
        "small": _small(today_rows, loose_rows, open_tasks, [goals.goal_projects(g["name"], local.links) for g in goal_rows]),
        "resume": resume.view(local.left, cards, now, _session()),
        "warnings": ["goals_note_too_large"] if too_large else [],
        "odd": f"Not shown: an entry in {named(list(found.odd))} has a time I can't use." if found.odd else "",
    }
    if found.state == "incomplete":
        view["message"] = why_incomplete(snapshot)
    shown = [row["id"] for row in now_rows + today_rows + loose_rows + ahead_rows] + [g["next"]["id"] for g in goal_rows if g["next"]] + \
        [t["id"] for g in goal_rows for t in g["tasks"]] + \
        [card["id"] for card in view["resume"].values() if card]
    return Home(vault, view, {id: id.partition(":")[2] for id in shown},
                open_tasks, {tasks.row_id(t): t for t in snapshot["tasks"] if t.get("archived") is not True}, local.kits)


def read_home(vault: Path, now: datetime, *, kit_dir: Path, state_dir: Path) -> Home:
    text, rev = goals.read_goals_note(vault)
    home = build_home(vault, read_snapshot(vault, now, state_dir=state_dir), now, Local.read(kit_dir, state_dir, now), text)
    home.view["goals"]["rev"] = rev  # what a milestone marked as reached is checked against
    rows = home.view["goals"]["rows"]
    found = [goal for goal in goals.own_goals(text or "", goals.load_links(state_dir)) if rows]
    ask = goals.attention(state_dir, found, {row["name"]: row["days"] for row in rows}, now.date()) if home.view["state"] != "incomplete" else None
    for row in rows:
        row["ask"] = {"why": ask[1], "milestone": ask[2]} if ask and ask[0] == row["name"] else None
    home.view["talk_with"] = talk_with(state_dir)
    home.view["aloud"] = aloud.view(state_dir.parent / "aloud")
    home.view["resting"] = resume.resting(state_dir, now)
    home.view["paused"] = pause.question(state_dir, resume.closing_day(now), vault)
    return home


# --- Actions ---------------------------------------------------------------------

def _kit(home: Home, row_id: str) -> kits.Kit:
    """What START opens for any open task. A task without a kit still gets a fresh workspace."""
    if row_id not in home.tasks:
        raise Told(STALE)
    return kits.kit_for(home.tasks[row_id], home.kits) or kits.Kit((), ())


def _run_steps(session: Session, steps: tuple[kits.Step, ...], entered: bool, emit: Callable[[dict], None],
               sleep: Callable[[float], None]) -> None:
    """Answers the panel as soon as everything was asked to open, then gathers windows that come late."""
    failed = session.run_steps(steps)
    emit({"ok": True, "failed": [{"index": session.kit.steps.index(step), "label": step.label} for step in failed],
          "workspace_failed": not entered})
    for _ in range(SETTLE_PASSES if steps else 0):
        sleep(1)
        session.settle()


def start(home: Home, row_id: str, *, desktop: Desktop, state_dir: Path, now: datetime,
          emit: Callable[[dict], None], sleep: Callable[[float], None] = time.sleep) -> None:
    session = Session(_kit(home, row_id), desktop)
    on = resume.load(state_dir, now)["on"]
    if on and on["id"] == row_id and 0 <= now.timestamp() - on["at"] < START_GUARD_SECONDS:
        emit({"ok": True, "failed": [], "workspace_failed": False})
        return
    resume.begin(state_dir, row_id, now)
    resume.rest(state_dir, False, now)
    entered = session.enter()
    resume.set_workspace(state_dir, row_id, session.workspace, _session())
    _run_steps(session, session.kit.steps, entered, emit, sleep)


def retry(home: Home, row_id: str, indexes: list[int], *, desktop: Desktop,
          emit: Callable[[dict], None], sleep: Callable[[float], None] = time.sleep) -> None:
    """The steps that failed, on the workspace the user is on."""
    session = Session(_kit(home, row_id), desktop)
    if not indexes or any(not 0 <= i < len(session.kit.steps) for i in indexes):
        raise Told("Nothing to retry.")
    session.workspace = desktop.active_workspace()
    _run_steps(session, tuple(session.kit.steps[i] for i in sorted(set(indexes))), True, emit, sleep)


def _task_workspace(state_dir: Path, now: datetime) -> str | None:
    """Where the started task was begun, while that session of Hyprland lasts."""
    on = resume.load(state_dir, now)["on"]
    return on["workspace"] if on and on["session"] == _session() else None


def back(state_dir: Path, *, now: datetime, desktop: Desktop) -> None:
    workspace = _task_workspace(state_dir, now)
    if not workspace:
        raise Told(STALE)
    desktop.go_to(workspace)


# --- What Start opens (change 0024) ------------------------------------------------

def open_apps(state_dir: Path, *, now: datetime, desktop: Desktop, apps: Mapping[str, kits.DesktopApp]) -> list[dict[str, str]]:
    """The applications on the started task's workspace, once, as the user stops. Looking never gets in the way of stopping."""
    workspace = _task_workspace(state_dir, now)
    try:
        classes = desktop.classes_on(workspace) if workspace else []
    except RuntimeError:
        classes = []
    return [{"id": app.app_id, "name": app.name} for app in kits.apps_of_classes(classes, apps)]


def remember(home: Home, row_id: str, keep: list[Any], for_all: bool, *, workspace: int = 0, kit_dir: Path,
             apps: Mapping[str, kits.DesktopApp], now: datetime) -> list[str]:
    """Store what Start opens. `keep`: "step:N" of the present kit, "app:ID" or "page:URL"; nothing means open nothing.

    `workspace`: the user's own number, or 0 for a fresh one.
    """
    old, task = _kit(home, row_id), home.tasks[row_id]
    steps: dict[tuple[str, str], kits.Step] = {}
    for key in keep:
        kind, _, value = str(key).partition(":")
        if kind == "step" and value.isdecimal() and int(value) < len(old.steps):
            step = old.steps[int(value)]
        elif kind == "app" and value in apps:
            step = kits.Step("app", value, apps[value].name)
        elif kind == "page" and kits.https(value):
            step = kits.Step("link", value, kits.urlsplit(value).hostname.removeprefix("www.")[:kits.MAX_KIT_NAME])
        else:
            raise Told("That page needs an https address." if kind == "page" else STALE)
        steps.setdefault((step.kind, step.target), step)
    if len(steps) > kits.MAX_KIT_STEPS:
        raise Told(f"START opens up to {kits.MAX_KIT_STEPS} things. Leave one out.")
    projects = _scope(task, home.kits) if for_all else ()
    if for_all and (not projects or None in map(kits.safe_name, projects)):
        raise Told("This task has no project I can use. Choose only this one.")
    if type(workspace) is not int or not 0 <= workspace <= kits.MAX_WORKSPACE:
        raise Told(STALE)
    kit = kits.Kit(projects, tuple(steps.values()), "" if for_all else task["path"], workspace)
    kits.save_kit(kit_dir, kit, now=now, forget_note=task["path"])
    return [step.label for step in kit.steps]


def open_row(home: Home, row_id: str, launch: Callable[[str], None]) -> None:
    if row_id not in home.notes:
        raise Told(STALE)
    launch(target_uri(home.vault, Target(home.notes[row_id])))


def open_goals(vault: Path, name: str | None, launch: Callable[[str], None]) -> None:
    note = resolve_note(vault, goals.GOALS_NOTE)
    if note is None:
        raise Told("There is no goals note yet. The first goal you accept here writes one.")
    if name and name not in note_headings(note):
        raise Told(f"Goals.md has no heading “{name}”.")
    launch(target_uri(vault, Target(goals.GOALS_NOTE, name or None)))


def goal_answered(vault: Path, name: str, state_dir: Path, now: datetime) -> None:
    goal = next((g for g in goals.parse_goals(goals.read_goals_note(vault)[0] or "") if g.name == name), None)
    if goal is None:
        raise Told(STALE)
    goals.answered(state_dir, goal, now.date())


def talk_with(state_dir: Path) -> str:
    """Who answers in the conversation about goals. Only the user changes it, never a failure."""
    chosen = read_json(state_dir / "talk-with.json").get("who")
    return chosen if chosen in model.NAMES else model.CHATGPT


def _planned(state_dir: Path, row_id: str, projects: list[str], days: list[str], now: datetime) -> list[str]:
    """Something was put on these days. Gives the task when something to say should be ready for it."""
    days = [day for day in days if day]
    for day in days:
        mark_planned(state_dir.parent, day)
    soon = any((datetime.fromisoformat(day).date() - now.date()).days <= 1 for day in days)
    return [row_id] if soon and prepare.load(state_dir)["allowed"].get(prepare.language(projects)) is True else []


# --- Command line ----------------------------------------------------------------

def _emit(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, separators=(",", ":")), flush=True)


def _done(worked: Any) -> None:
    """For the small stores, which answer whether there was anything to change."""
    if not worked:
        raise Told(STALE)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="perseverance-home", description="Home panel engine")
    parser.add_argument("--vault", type=Path, default=settings.VAULT)
    parser.add_argument("--timezone", default=settings.local_zone_name(), help="IANA zone (default: system)")
    sub = parser.add_subparsers(dest="command", required=True)
    # On standard input: `add` reads {"text": …} and maybe a day, length and project, `stop` and `line` {"line": …}, `remember` {"keep": […], "all": …}, `said` {"missing": …}.
    for name in ("view", "back", "rest", "wake", "stop", "finish", "undo-place", "undo-change", "add", "apps", "tell-phone", "look-back"):
        sub.add_parser(name)
    for name in ("start", "retry", "open", "line", "forget", "remember", "said", "put-away"):
        sub.add_parser(name).add_argument("row_id")
    for name in ("stop", "finish"):
        sub.choices[name].add_argument("--look", action="store_true", help="also name the open applications")
    one = sub.add_parser("change", help="one change to one task: what change.py lists")
    one.add_argument("row_id")
    one.add_argument("what")
    sub.choices["retry"].add_argument("indexes", type=int, nargs="+")
    for name in ("said", "put-away"):
        sub.choices[name].add_argument("key", help="of the exercise it is about")
    allow = sub.add_parser("allow")
    allow.add_argument("language")
    allow.add_argument("answer", choices=("yes", "no"))
    sub.add_parser("open-goals").add_argument("name", nargs="?")
    sub.add_parser("goal-answered").add_argument("goal")
    sub.add_parser("pause").add_argument("site")
    paused = sub.add_parser("paused")
    paused.add_argument("site")
    paused.add_argument("choice", choices=pause.CHOICES)
    sub.add_parser("pause-helped").add_argument("said", choices=pause.ANSWERS)
    sub.add_parser("talk-with").add_argument("who", choices=tuple(model.NAMES))
    return parser


def _run(args: argparse.Namespace) -> dict[str, Any] | None:
    """One command. The answer, or None when the command has given it already."""
    vault, state_dir, kit_dir = args.vault.expanduser(), settings.state_dir("home"), settings.state_dir("today")
    now, command, row = datetime.fromtimestamp(time.time(), ZoneInfo(args.timezone)), args.command, getattr(args, "row_id", "")

    def desktop() -> Any:  # only when needed: loading GLib takes a moment
        from .desktop import HyprDesktop
        return HyprDesktop()

    def apps() -> dict[str, kits.DesktopApp]:
        from .desktop import installed_apps
        return installed_apps()

    def launch(uri: str) -> None:
        from .desktop import launch_uri
        launch_uri(uri)

    def said() -> dict[str, Any]:
        return json.loads(sys.stdin.read(64 * 1024))

    def home() -> Home:
        return read_home(vault, now, kit_dir=kit_dir, state_dir=state_dir)

    if command in ("view", "tell-phone"):  # what he did on the phone comes first, so that nothing here shows the time before
        try:
            phone.take(vault, now, state_dir, lambda: read_snapshot(vault, now, state_dir=state_dir))
        except (Told, OSError, ValueError, KeyError, TypeError) as error:
            print(f"perseverance-home: phone: {type(error).__name__}", file=sys.stderr)  # its text could name a file
    look = {"apps": open_apps(state_dir, now=now, desktop=desktop(), apps=apps())} if getattr(args, "look", False) else {}
    if command == "view":
        return home().view
    if command == "start":
        return start(home(), row, desktop=desktop(), state_dir=state_dir, now=now, emit=_emit)
    if command == "retry":
        return retry(home(), row, args.indexes, desktop=desktop(), emit=_emit)
    if command == "apps":
        found = sorted(apps().values(), key=lambda app: app.name.casefold())
        return {"ok": True, "apps": [{"id": app.app_id, "name": app.name} for app in found]}
    if command == "remember":
        chosen, current = said(), home()
        return {"ok": True, "opens": remember(replace(current, tasks=current.known), row, chosen["keep"], chosen["all"] is True, now=now, workspace=chosen["workspace"],
                                              kit_dir=kit_dir, apps=apps())}
    if command == "put-away":
        times = prepare.put_away(state_dir, row, args.key)
        _done(times)
        return {"ok": True, "times": times}
    if command == "pause":
        return {"ok": True, **pause.planned(read_snapshot(vault, now, state_dir=state_dir), now, kits.load_kits(kit_dir), state_dir, args.site, _session())}
    if command == "look-back":
        snapshot = read_snapshot(vault, now, state_dir=state_dir)
        if not snapshot["complete"]:
            raise Told(why_incomplete(snapshot))
        return {"ok": True, **past.look_back(
            snapshot, goals.read_goals_note(vault)[0] or "", goals.load_links(state_dir),
            planned_days(state_dir.parent),
            ((thought.at.astimezone(now.tzinfo).date(), thought.text) for thought in catch.Store(vault).thoughts()), now.date(), goals.DIRECTION)}
    if command == "tell-phone":
        current = home()
        written = [phone.tell(vault, current.view, current.tasks, current.kits, now, state_dir),
                   pause.tell_phone(vault, read_snapshot(vault, now, state_dir=state_dir), now, current.kits, state_dir)]
        return {"ok": True, "written": any(written), "prepare": current.view["state"] != "incomplete" and prepare.phone_wants(prepare.load(state_dir), current.tasks) is not None}
    if command == "talk-with":
        write_state(state_dir / "talk-with.json", {"who": args.who})
        return {"ok": True, "problem": model.missing_login(args.who)}
    if command == "finish":
        current = home()
        on = current.view["resume"]["on"]
        _done(on)
        if on["repeats"]:
            resume.settle(state_dir, on["id"], now, over=True)
            return {"ok": True, "undo": False, "said": "Good. " + change.REPEATS + " Tick it there.", **look}
        return {"ok": True, "undo": True, "said": change.change(vault, current.tasks[on["id"]], "done", state_dir, now), **look}
    if command == "change":
        task = home().tasks.get(row)
        _done(task)
        return {"ok": True, "said": change.change(vault, task, args.what, state_dir, now),
                "prepare": _planned(state_dir, row, tasks.projects_of(task), change.days_of(args.what), now)}
    if command == "add":
        asked = said()
        told, row = change.add(vault, asked, state_dir, now)
        return {"ok": True, "said": told, "prepare": _planned(state_dir, row, [asked.get("project") or ""], [(asked.get("day") or "")[:10]], now)}
    if command == "undo-change":
        return {"ok": True, "said": change.undo(vault, state_dir, now)}
    {"back": lambda: back(state_dir, now=now, desktop=desktop()),
     "rest": lambda: resume.rest(state_dir, True, now),
     "wake": lambda: resume.rest(state_dir, False, now),
     "open": lambda: open_row(home(), row, launch),
     "open-goals": lambda: open_goals(vault, args.name, launch),
     "goal-answered": lambda: goal_answered(vault, args.goal, state_dir, now),
     "paused": lambda: pause.count(state_dir, args.site, args.choice, now),
     "pause-helped": lambda: pause.answer(state_dir, resume.closing_day(now), args.said),
     "stop": lambda: _done(resume.stop(state_dir, said()["line"], now)),
     "line": lambda: _done(resume.change_line(state_dir, row, said()["line"], now)),
     "forget": lambda: _done(resume.forget(state_dir, row, now)),
     "undo-place": lambda: _done(resume.undo(state_dir)),
     "said": lambda: _done(prepare.said(state_dir, row, args.key, said()["missing"])),
     "allow": lambda: _done(prepare.allow(state_dir, args.language, args.answer == "yes"))}[command]()
    return {"ok": True, **look}


def main(argv: list[str] | None = None) -> int:
    try:
        answer = _run(_parser().parse_args(argv))
        if answer is not None:
            _emit(answer)
    except Told as error:
        _emit({"ok": False, "error": str(error)})
    except (RuntimeError, OSError) as error:
        _emit({"ok": False, "error": f"Couldn't do that: {error}"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

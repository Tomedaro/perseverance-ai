"""Today on the phone (ADR 0027): the names of the open tasks go there, and what he did with them comes back.

Everything lies in `Perseverance/Phone/` in the synced vault, and every file has one writing device:

    tasks.json                 this computer: the open tasks, a few things to say, and which changes were taken
    changes/<ms>-<4 hex>.json  the phone: one thing he did, never changed afterwards; the phone deletes it once it was taken

The phone cannot ask back, so a change names the note as it was when the phone was told. When the note is another one by now,
it is left alone, and the phone says so. What was taken, with its way back, is private state: `home/phone.json`.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping

from . import change, prepare, resume, settings, tasks
from .files import Refused, Told, locked, read_json, replace_file, revision, write_state
from .kits import kit_for
from .notes import resolve_note
from .pause import PHONE, phone_app
from .reminders import mark_planned

NAME = re.compile(r"\d{13}-[0-9a-f]{4}")
TASK = re.compile(r"done|let-go|no-day|day:\d{4}-\d\d-\d\d(T\d\d:\d\d)?")
REV = 16           # characters of a revision are enough to tell two versions of a note apart
MAX_TAKEN = 200    # changes that are remembered, longer than any of them stays in the folder
MAX_WAYS = 30      # of which the last ones can be taken back from the phone
LOST = timedelta(days=2)  # after this, what an UNDO is about is not expected any more


def _state(state_dir: Path) -> dict[str, dict[str, Any]]:
    data = read_json(state_dir / "phone.json", 64 * tasks.MAX_NOTE)
    return {part: data[part] if isinstance(data.get(part), dict) else {} for part in ("taken", "refused")}


def _asked(folder: Path, now: datetime) -> dict[str, dict[str, Any]]:
    """What the phone wrote, in the order he did it. A file that is still arriving is left for the next time."""
    found = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        one = read_json(path, 16 * 1024)
        try:
            at = datetime.fromisoformat(one["at"]).astimezone(now.tzinfo)
        except (KeyError, TypeError, ValueError):
            continue
        if NAME.fullmatch(path.stem) and one.get("version") == 1 and isinstance(one.get("what"), str):
            found[path.stem] = {**one, "at": min(at, now)}
    return found


def _change_task(vault: Path, one: Mapping[str, Any], open_tasks: Mapping[str, Any], ways: Mapping[str, Any], state_dir: Path,
                 now: datetime, keep: Callable[[dict[str, Any]], None]) -> None:
    what, task = one["what"], open_tasks.get(str(one.get("id")))
    if not TASK.fullmatch(what):
        raise Told("The laptop does not know that change.")
    if task is None:
        if what == "done":  # finished here as well: both agree
            return
        raise Told("It is not open any more.")
    note = resolve_note(vault, task["path"])
    present = revision(note) if note else ""
    mine = {hashlib.sha256(way["after"].encode()).hexdigest() for way in ways.values() if way and way["path"] == task["path"]}
    if present[:REV] != one.get("rev") and present not in mine:
        raise Told("It was changed on the laptop meanwhile, so I left it alone.")
    change.change(vault, task, what, state_dir, now, at=one["at"], keep=keep)
    for day in change.days_of(what):
        mark_planned(state_dir.parent, day)


def _do(vault: Path, one: Mapping[str, Any], open_tasks: Mapping[str, Any], ways: Mapping[str, Any], state_dir: Path, now: datetime,
        keep: Callable[[dict[str, Any]], None]) -> None:
    if one["what"] in ("rest", "wake"):
        if resume.closing_day(one["at"]) == resume.closing_day(now):
            resume.rest(state_dir, one["what"] == "rest", now)
    elif one["what"] == "said":
        prepare.said_on_phone(state_dir, str(one.get("key")), one.get("missing"))
    elif one["what"] == "undo":
        if way := ways.get(str(one.get("of"))):
            change.take_back(vault, way, state_dir, now)
    else:
        _change_task(vault, one, open_tasks, ways, state_dir, now, keep)


def take(vault: Path, now: datetime, state_dir: Path, read: Callable[[], Mapping[str, Any]]) -> int:
    """Does what the phone asked since the last time, each once. `read`: the snapshot of the tasks. Gives how many."""
    folder = vault / PHONE / "changes"
    if not folder.is_dir():
        return 0
    with locked(state_dir / "phone.lock"):
        state, asked = _state(state_dir), _asked(folder, now)
        taken, new = state["taken"], {}
        for key, one in asked.items():
            if key not in taken:
                new[key] = one
        both = {str(one.get("of")) for one in new.values() if one["what"] == "undo"} & new.keys()
        # The thing itself has not arrived yet: it would be done after it was taken back.
        new = {key: one for key, one in new.items() if one["what"] != "undo" or one.get("of") in new or one.get("of") in taken or now - one["at"] > LOST}
        if not new:
            return 0

        def save() -> None:
            keys = [*taken][-MAX_TAKEN:]
            kept = {key: taken[key] if key in keys[-MAX_WAYS:] else None for key in keys}
            write_state(state_dir / "phone.json", {"taken": kept, "refused": {k: v for k, v in state["refused"].items() if k in kept}})

        snapshot = None
        for key, one in new.items():
            def keep(way: dict[str, Any], key: str = key) -> None:
                taken[key] = way
                save()
            if key in both or (one["what"] == "undo" and one.get("of") in both):
                taken[key] = None  # he took it back before it came here
                continue
            snapshot = snapshot or read()
            if not snapshot["complete"]:
                save()
                return 0
            try:
                _do(vault, one, {tasks.row_id(t): t for t in snapshot["tasks"] if tasks.is_open(t)}, taken, state_dir, now, keep)
                if one["what"] not in ("said", "rest", "wake"):
                    snapshot = None  # the next one may be about the same task
            except (Told, Refused) as error:
                state["refused"][key] = {"title": str(one.get("title") or "")[:200], "why": str(error) if isinstance(error, Told) else change.UNSAFE}
            taken.setdefault(key, None)
            save()
        save()
        return len(new)


def tell(vault: Path, view: Mapping[str, Any], open_tasks: Mapping[str, Any], known: Mapping[str, Any], now: datetime, state_dir: Path) -> bool:
    """Writes what the phone shows, if that changed. After an incomplete read the phone keeps what it has. Repeating tasks
    stay away: only TaskNotes moves them on."""
    if view["state"] == "incomplete":
        return False
    rows = []
    for row in [*view["today"], *view["loose"], *view["ahead"]]:
        task = open_tasks.get(row["id"])
        if not task or task.get("recurrence") or row.get("status") == "done" or not (note := resolve_note(vault, task["path"])):
            continue
        name, package = phone_app(task["title"], task, kit_for(task, known))
        day = row["day"] if "day" in row else "" if "carried_from" in row else now.date().isoformat()
        rows.append({"id": row["id"], "rev": revision(note)[:REV], "title": task["title"], "project": row["project"], "minutes": row["estimate"],
                     "day": day, "time": "" if row.get("time", "—") == "—" else row["time"], "opens": name, "app": package})
    state, prepared = _state(state_dir), prepare.load(state_dir)
    here = [path.stem for path in sorted((vault / PHONE / "changes").glob("*.json"))]
    text = json.dumps({
        "version": 1, "night": settings.NIGHT, "resting": resume.closing_day(now).isoformat() if resume.resting(state_dir, now) else "",
        "rows": rows, "small": view["small"],
        "sets": [{part: one[part] for part in ("key", "id", "language", "question", "words", "begin", "example")} for one in prepare.for_phone(prepared, open_tasks)],
        "taken": [key for key in here if key in state["taken"]], "refused": {key: state["refused"][key] for key in here if key in state["refused"]},
    }, ensure_ascii=False)
    path = vault / PHONE / "tasks.json"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    replace_file(path, text)
    return True

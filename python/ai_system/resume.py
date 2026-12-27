"""Where the user left a task (change 0023).

One private file next to the panel's other state. It is never written to the vault and never part of a model prompt.
A start is what the user pressed, not evidence of work.

    on        the task that was started last, until it is stopped, finished or another one is started
    places    for each task: one line in the user's words (may be empty) and when it was left
    finished  tasks the user called finished, and the day; the evening close offers them as done
    before    the same three as they were before the last stop, finish, forget or changed line, for undo
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from .io_utils import atomic_write_json

MAX_BYTES = 256 * 1024
MAX_LINE = 300
MAX_PLACES = 100
STALE_DAYS = 7


def closing_day(now: datetime) -> date:
    """The day an evening belongs to: until four in the morning it is still the one before."""
    return (now - timedelta(hours=4)).date()


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid(data: Any) -> dict[str, Any]:
    data = data if isinstance(data, dict) else {}
    on, places, finished = data.get("on"), data.get("places"), data.get("finished")
    if not (isinstance(on, dict) and isinstance(on.get("id"), str) and _number(on.get("at"))):
        on = None
    return {
        "on": on and {"id": on["id"], "at": on["at"], "workspace": on.get("workspace"), "session": on.get("session")},
        "places": {k: {"line": v["line"], "at": v["at"], "started": v.get("started") is True}
                   for k, v in (places.items() if isinstance(places, dict) else ())
                   if isinstance(v, dict) and isinstance(v.get("line"), str) and _number(v.get("at"))},
        "finished": {k: v for k, v in (finished.items() if isinstance(finished, dict) else ()) if isinstance(v, str)}}


def _read(state_dir: Path) -> dict[str, Any]:
    try:
        with open(Path(state_dir) / "resume.json", "rb") as stream:
            data = json.loads(stream.read(MAX_BYTES))
    except (OSError, ValueError):
        data = {}
    return {**_valid(data), "before": data.get("before") if isinstance(data, dict) else None}


def load(state_dir: Path, now: datetime) -> dict[str, Any]:
    """The state as it counts now: a task that was started on an earlier day and never stopped is a place."""
    state = _read(state_dir)
    on = state["on"]
    if on and closing_day(datetime.fromtimestamp(on["at"], now.tzinfo)) != closing_day(now):
        _leave(state, on["at"], started=True)
    today = closing_day(now).isoformat()
    state["finished"] = {k: v for k, v in state["finished"].items() if v == today}
    return state


def _leave(state: dict[str, Any], at: float, *, started: bool) -> None:
    """The started task becomes a place, with the line it had. `started`: nobody said when it was left."""
    on, state["on"] = state["on"], None
    old = state["places"].get(on["id"])
    if old is None or old["at"] < at:
        state["places"][on["id"]] = {"line": old["line"] if old else "", "at": at, "started": started}


def _save(state_dir: Path, state: dict[str, Any], before: dict[str, Any] | None = None) -> None:
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    latest = sorted(state["places"].items(), key=lambda item: item[1]["at"])[-MAX_PLACES:]
    path = folder / "resume.json"
    if not path.exists():
        path.touch(mode=0o600)
    atomic_write_json(path, {"on": state["on"], "places": dict(latest), "finished": state["finished"],
                             "before": before and {k: before[k] for k in ("on", "places", "finished")}})
    os.chmod(path, 0o600)


def clean(line: Any) -> str:
    text = line if isinstance(line, str) else ""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:MAX_LINE]


# --- What the user presses ---------------------------------------------------------

def begin(state_dir: Path, row_id: str, now: datetime) -> None:
    state = load(state_dir, now)
    if state["on"] and state["on"]["id"] != row_id:
        _leave(state, now.timestamp(), started=False)
    state["on"] = {"id": row_id, "at": now.timestamp(), "workspace": None, "session": None}
    state["finished"].pop(row_id, None)
    _save(state_dir, state)


def set_workspace(state_dir: Path, row_id: str, workspace: str | None, session: str | None) -> None:
    state = _read(state_dir)
    if state["on"] and state["on"]["id"] == row_id:
        state["on"].update(workspace=workspace, session=session)
        _save(state_dir, state)


def stop(state_dir: Path, line: Any, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if not state["on"]:
        return False
    state["places"][state["on"]["id"]] = {"line": clean(line), "at": now.timestamp(), "started": False}
    state["on"] = None
    _save(state_dir, state, before)
    return True


def finish(state_dir: Path, now: datetime, *, repeats: bool) -> bool:
    """`repeats`: the evening close cannot tick a repeating task, so it is not marked for it."""
    before, state = load(state_dir, now), load(state_dir, now)
    if not state["on"]:
        return False
    row_id, state["on"] = state["on"]["id"], None
    state["places"].pop(row_id, None)
    if not repeats:
        state["finished"][row_id] = closing_day(now).isoformat()
    _save(state_dir, state, before)
    return True


def change_line(state_dir: Path, row_id: str, line: Any, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if row_id not in state["places"]:
        if not state["on"] or state["on"]["id"] != row_id:
            return False
        state["places"][row_id] = {"line": "", "at": state["on"]["at"], "started": True}  # the started task has a line too
    state["places"][row_id]["line"] = clean(line)
    _save(state_dir, state, before)
    return True


def forget(state_dir: Path, row_id: str, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if state["places"].pop(row_id, None) is None:
        return False
    _save(state_dir, state, before)
    return True


def undo(state_dir: Path) -> bool:
    before = _read(state_dir)["before"]
    if not isinstance(before, dict):
        return False
    _save(state_dir, _valid(before))
    return True


# --- Closing the day ----------------------------------------------------------------

def snapshot(state_dir: Path, row_ids: list[str], now: datetime) -> dict[str, Any]:
    """What closing the day is about to change, for its undo."""
    state = load(state_dir, now)
    return {"on": state["on"] if state["on"] and state["on"]["id"] in row_ids else None,
            "places": {i: state["places"].get(i) for i in row_ids}, "finished": {i: state["finished"].get(i) for i in row_ids}}


def close_day(state_dir: Path, choices: Mapping[str, str], lines: Mapping[str, Any], now: datetime) -> None:
    """Done and let go end a place. A task moved to tomorrow keeps its line, or gets the one written for it."""
    if not choices:
        return
    state = load(state_dir, now)
    for row_id, choice in choices.items():
        if state["on"] and state["on"]["id"] == row_id:
            _leave(state, now.timestamp(), started=False)
        state["finished"].pop(row_id, None)
        old = state["places"].get(row_id)
        if choice != "tomorrow":
            state["places"].pop(row_id, None)
        elif row_id in lines and (old or clean(lines[row_id])):
            state["places"][row_id] = {**(old or {"at": now.timestamp(), "started": False}), "line": clean(lines[row_id])}
    _save(state_dir, state)


def restore(state_dir: Path, old: Any, now: datetime) -> None:
    if not isinstance(old, dict):
        return
    state = load(state_dir, now)
    for part in ("places", "finished"):
        for row_id, value in (old.get(part) or {}).items():
            if value is None:
                state[part].pop(row_id, None)
            else:
                state[part][row_id] = value
    state["on"] = state["on"] or old.get("on")
    _save(state_dir, _valid(state))


# --- For the panel --------------------------------------------------------------------

def when(at: float, now: datetime) -> str:
    moment = datetime.fromtimestamp(at, now.tzinfo)
    days = (now.date() - moment.date()).days
    clock = moment.strftime("%H:%M")
    return f"today, {clock}" if days <= 0 else f"yesterday, {clock}" if days == 1 else \
        f"{days} days ago, {moment.strftime('%a %d %b').upper()}"


def view(state: dict[str, Any], tasks: Mapping[str, dict[str, Any]], now: datetime, session: str | None) -> dict[str, Any]:
    """The started task and the latest place, among `tasks`: the open ones, by row ID, with what the card shows."""
    on, places = state["on"], {k: v for k, v in state["places"].items() if k in tasks and k not in state["finished"]}
    if on and on["id"] in tasks:
        return {"on": {**tasks[on["id"]], "id": on["id"], "since": datetime.fromtimestamp(on["at"], now.tzinfo).strftime("%H:%M"),
                       "line": places.get(on["id"], {"line": ""})["line"],
                       "back": bool(on["workspace"]) and on["session"] == session,
                       "workspace": on["workspace"] if on["session"] == session else None}, "place": None}
    if not places:
        return {"on": None, "place": None}
    row_id, place = max(places.items(), key=lambda item: item[1]["at"])
    moment = datetime.fromtimestamp(place["at"], now.tzinfo)
    return {"on": None, "place": {**tasks[row_id], "id": row_id, "line": place["line"], "started": place["started"],
                                  "when": when(place["at"], now), "old": (now.date() - moment.date()).days >= STALE_DAYS,
                                  "at": moment.strftime("%H:%M") if moment.date() == now.date() else ""}}

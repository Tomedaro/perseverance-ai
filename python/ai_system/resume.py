"""Where the user left a task (change 0023).

One private file next to the panel's other state. It is never written to the vault and never part of a model prompt.
A start is what the user pressed, not evidence of work.

    on        the task that was started last, until it is stopped, finished or another one is started
    places    for each task: one line in the user's words (may be empty) and when it was left
    before    the same two as they were before the last stop, forget or changed line, for undo
"""
from __future__ import annotations

import functools
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping

from . import settings
from .files import locked, one_line, read_json, write_state

MAX_LINE = 300
MAX_PLACES = 100
STALE_DAYS = 7


def closing_day(now: datetime) -> date:
    """The day an evening belongs to: for some hours after midnight it is still the one before."""
    return (now - timedelta(minutes=settings.NIGHT)).date()


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid(data: Any) -> dict[str, Any]:
    data = data if isinstance(data, dict) else {}
    on, places = data.get("on"), data.get("places")
    if not (isinstance(on, dict) and isinstance(on.get("id"), str) and _number(on.get("at"))):
        on = None
    return {
        "on": on and {"id": on["id"], "at": on["at"], "workspace": on.get("workspace"), "session": on.get("session")},
        "places": {k: {"line": v["line"], "at": v["at"], "started": v.get("started") is True}
                   for k, v in (places.items() if isinstance(places, dict) else ())
                   if isinstance(v, dict) and isinstance(v.get("line"), str) and _number(v.get("at"))}}


def _read(state_dir: Path) -> dict[str, Any]:
    data = read_json(state_dir / "resume.json")
    return {**_valid(data), "before": data.get("before")}


def _save(state_dir: Path, state: dict[str, Any], before: dict[str, Any] | None = None) -> None:
    latest = sorted(state["places"].items(), key=lambda item: item[1]["at"])[-MAX_PLACES:]
    write_state(state_dir / "resume.json", {"on": state["on"], "places": dict(latest),
                                            "before": before and {k: before[k] for k in ("on", "places")}})


def load(state_dir: Path, now: datetime) -> dict[str, Any]:
    """The state as it counts now: a task that was started on an earlier day and never stopped is a place."""
    state = _read(state_dir)
    on = state["on"]
    if on and closing_day(datetime.fromtimestamp(on["at"], now.tzinfo)) != closing_day(now):
        _leave(state, on["at"], started=True)
    return state


def _leave(state: dict[str, Any], at: float, *, started: bool) -> None:
    """The started task becomes a place, with the line it had. `started`: nobody said when it was left."""
    on, state["on"] = state["on"], None
    old = state["places"].get(on["id"])
    if old is None or old["at"] < at:
        state["places"][on["id"]] = {"line": old["line"] if old else "", "at": at, "started": started}


def clean(line: Any) -> str:
    text = line if isinstance(line, str) else ""
    return one_line("".join(c if c.isprintable() else " " for c in text), MAX_LINE)


def _alone(change: Callable) -> Callable:
    """Several engines change this file: each reads and writes it under one lock. None of these may call another."""
    @functools.wraps(change)
    def run(state_dir: Path, *args: Any, **more: Any) -> Any:
        with locked(state_dir / "resume.lock"):
            return change(state_dir, *args, **more)
    return run


# --- What the user presses ---------------------------------------------------------

@_alone
def begin(state_dir: Path, row_id: str, now: datetime) -> None:
    state = load(state_dir, now)
    if state["on"] and state["on"]["id"] != row_id:
        _leave(state, now.timestamp(), started=False)
    state["on"] = {"id": row_id, "at": now.timestamp(), "workspace": None, "session": None}
    _save(state_dir, state)


@_alone
def set_workspace(state_dir: Path, row_id: str, workspace: str | None, session: str | None) -> None:
    state = _read(state_dir)
    if state["on"] and state["on"]["id"] == row_id:
        state["on"].update(workspace=workspace, session=session)
        _save(state_dir, state)


@_alone
def stop(state_dir: Path, line: Any, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if not state["on"]:
        return False
    state["places"][state["on"]["id"]] = {"line": clean(line), "at": now.timestamp(), "started": False}
    state["on"] = None
    _save(state_dir, state, before)
    return True


@_alone
def change_line(state_dir: Path, row_id: str, line: Any, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if row_id not in state["places"]:
        if not state["on"] or state["on"]["id"] != row_id:
            return False
        state["places"][row_id] = {"line": "", "at": state["on"]["at"], "started": True}  # the started task has a line too
    state["places"][row_id]["line"] = clean(line)
    _save(state_dir, state, before)
    return True


@_alone
def forget(state_dir: Path, row_id: str, now: datetime) -> bool:
    before, state = load(state_dir, now), load(state_dir, now)
    if state["places"].pop(row_id, None) is None:
        return False
    _save(state_dir, state, before)
    return True


@_alone
def undo(state_dir: Path) -> bool:
    before = _read(state_dir)["before"]
    if not isinstance(before, dict):
        return False
    _save(state_dir, _valid(before))
    return True


# --- A change to the task ------------------------------------------------------------

def _settle(state: dict[str, Any], row_id: str, now: datetime, over: bool) -> None:
    if state["on"] and state["on"]["id"] == row_id:
        _leave(state, now.timestamp(), started=False)
    if over:
        state["places"].pop(row_id, None)


@_alone
def settle(state_dir: Path, row_id: str, now: datetime, *, over: bool) -> None:
    """A task that is `over` has no place to come back to. One that waits for another day is left, and keeps its line."""
    state = load(state_dir, now)
    _settle(state, row_id, now, over)
    _save(state_dir, state)


def way_back(state_dir: Path, row_id: str, now: datetime, over: bool | None) -> dict[str, Any]:
    """What `settle` is about to end or move, for UNDO, and the place it will leave. `over` None: it is not called."""
    state = load(state_dir, now)
    way = {"on": state["on"] if state["on"] and state["on"]["id"] == row_id else None, "place": state["places"].get(row_id)}
    if over is not None:
        _settle(state, row_id, now, over)
    return {**way, "left": state["places"].get(row_id)}


@_alone
def restore(state_dir: Path, row_id: str, way: Any, now: datetime) -> None:
    """What he did with the task since then counts more than the way back: a line of his is never replaced by an older one."""
    state = load(state_dir, now)
    if not isinstance(way, dict) or state["places"].get(row_id) != way.get("left"):
        return
    state["places"].pop(row_id, None)
    if way.get("place"):
        state["places"][row_id] = way["place"]
    if way.get("on") and not state["on"]:
        state["on"] = {**way["on"], "id": row_id}
    _save(state_dir, _valid(state))


@_alone
def rename(state_dir: Path, old: str, new: str, now: datetime) -> None:
    """The note of a task has another name: its place and its start go along."""
    state = load(state_dir, now)
    if old in state["places"]:
        state["places"][new] = state["places"].pop(old)
    if state["on"] and state["on"]["id"] == old:
        state["on"]["id"] = new
    _save(state_dir, state)


# --- For the panel --------------------------------------------------------------------

def when(at: float, now: datetime) -> str:
    moment = datetime.fromtimestamp(at, now.tzinfo)
    days = (now.date() - moment.date()).days
    clock = moment.strftime("%H:%M")
    return f"today, {clock}" if days <= 0 else f"yesterday, {clock}" if days == 1 else \
        f"{days} days ago, {moment.strftime('%a %d %b').upper()}"


def view(state: dict[str, Any], tasks: Mapping[str, dict[str, Any]], now: datetime, session: str | None) -> dict[str, Any]:
    """The started task and the latest place, among `tasks`: the open ones, by row ID, with what the card shows."""
    on, places = state["on"], {k: v for k, v in state["places"].items() if k in tasks}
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


# --- Rest ------------------------------------------------------------------------------

def rest(state_dir: Path, on: bool, now: datetime) -> None:
    """He rests on purpose, until the night is over. Nothing is offered meanwhile, and no pause comes up."""
    write_state(state_dir / "rest.json", {"day": closing_day(now).isoformat() if on else ""})


def resting(state_dir: Path, now: datetime) -> bool:
    return read_json(state_dir / "rest.json").get("day") == closing_day(now).isoformat()

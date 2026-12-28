"""What the day holds around now: one thing, several that need a choice, or what comes next.

Something is planned for now only with a start and an end around this moment. Two different tasks at once stay a
question: the code never chooses between them. An entry that makes no sense is left out and named, so that one odd line
in a calendar cannot hide the day.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any, Iterable, Mapping
from zoneinfo import ZoneInfo

from . import tasks
from .kits import Kit, kit_for


@dataclass(frozen=True)
class Row:
    label: str
    when: str  # "12:00–12:30"; empty: some time today
    path: str
    task: dict[str, Any] | None  # None: a time block in a daily note
    kit: Kit | None = None


@dataclass(frozen=True)
class TodayView:
    state: str  # incomplete | now | choose | today | empty
    rows: tuple[Row, ...] = ()
    odd: tuple[str, ...] = ()  # notes with an entry that makes no sense


@dataclass(frozen=True)
class Timed:
    start: datetime
    end: datetime
    label: str
    path: str
    task: dict[str, Any] | None


def _moment(value: Any, zone: ZoneInfo) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment.astimezone(zone) if moment.tzinfo else moment.replace(tzinfo=zone)


def _linked(block: Mapping[str, Any], everything: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The first task a time block links to, by path or, as Obsidian does, by a name that only one of them has."""
    for link in block.get("attachments") or []:
        if match := re.fullmatch(r"\[\[([^\[\]|#]+)([|#][^\[\]]*)?\]\]", link):
            name = match[1].strip().removesuffix(".md")
            found = [t for t in everything if t["path"] == name + ".md"] or [t for t in everything if PurePosixPath(t["path"]).stem == name]
            if len(found) == 1:
                return found[0]
    return None


def timed(snapshot: Mapping[str, Any], zone: ZoneInfo) -> tuple[list[Timed], tuple[str, ...]]:
    """Everything with a start and an end, by time, and the notes whose entries make no sense."""
    by_id, found, odd = _by_id(snapshot), [], []
    for entry in snapshot["entries"]:
        task = by_id.get(str(entry.get("taskId")))
        if task is None or not _planned(entry, task) or entry["allDay"] or not tasks.estimate(task):
            continue
        start, end = _moment(entry.get("start"), zone), _moment(entry.get("end"), zone)
        if start and end and start < end:
            found.append(Timed(start, end, task["title"], task["path"], task))
        else:
            odd.append(task["path"])
    for block in snapshot["timeblocks"]:
        start, end = (_moment(f"{block['day']}T{block.get(clock)}", zone) for clock in ("startTime", "endTime"))
        task = _linked(block, snapshot["tasks"])
        label = (block.get("title") or "").strip() or (task["title"] if task else "")
        if not start or not end or start >= end or not label:
            odd.append(block["path"])
        elif not task or task.get("archived") is not True:
            found.append(Timed(start, end, label, task["path"] if task else block["path"], task))
    return sorted(found, key=lambda t: (t.start, t.end, t.label)), tuple(dict.fromkeys(odd))


def _by_id(snapshot: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(task.get("id") or task["path"]): task for task in snapshot["tasks"]}


def _planned(entry: Mapping[str, Any], task: Mapping[str, Any]) -> bool:
    return entry.get("type") in ("scheduled", "recurring") and not entry.get("isCompleted") and not entry.get("isSkipped") \
        and task.get("archived") is not True


def _rows(things: Iterable[Timed], kits: Mapping[str, Kit]) -> list[Row]:
    """One row for each task, also when a calendar entry and a time block both hold it."""
    rows: dict[Any, Row] = {}
    for thing in things:
        rows.setdefault(thing.path if thing.task else thing, Row(
            thing.label, f"{thing.start:%H:%M}–{thing.end:%H:%M}", thing.path, thing.task, kit_for(thing.task, kits)))
    return list(rows.values())


def choose_view(snapshot: Mapping[str, Any], now: datetime, kits: Mapping[str, Kit] | None = None) -> TodayView:
    if not snapshot["complete"]:
        return TodayView("incomplete")
    kits, (things, odd) = kits or {}, timed(snapshot, now.tzinfo)
    current = _rows((t for t in things if t.start <= now < t.end), kits)
    if current:
        return TodayView("now" if len(current) == 1 else "choose", tuple(current), odd)
    later = _rows((t for t in things if t.start > now and t.start.date() == now.date()), kits)
    by_id, listed = _by_id(snapshot), {row.path for row in later}
    whole_day = []
    for entry in snapshot["entries"]:
        task = by_id.get(str(entry.get("taskId")))
        if task and _planned(entry, task) and entry["allDay"] and task["path"] not in listed \
                and (entry.get("instanceDate") or entry.get("start")) == now.date().isoformat():
            listed.add(task["path"])
            whole_day.append(Row(task["title"], "", task["path"], task, kit_for(task, kits)))
    rows = whole_day + later
    return TodayView("today" if rows else "empty", tuple(rows), odd)

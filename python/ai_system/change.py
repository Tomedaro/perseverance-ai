"""One change to one task, written when it is pressed: the same in every room of the panel (ADR 0024).

    done            finished, on the day the evening belongs to
    let-go          archived, as TaskNotes does it
    day:DATE[THH:MM]  on that day, at that time or the one it had
    time:HH:MM      at that time of its day; `no-time` at none
    no-day          among the loose ends
    length:N        how many minutes it takes

Several at once stand beside each other: "day:2026-12-27T18:30 length:15". The last change can be taken back, until its
note changes.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from . import goals, prepare, resume, tasks
from .files import Refused, Told, read_json, replace_file, write_state
from .notes import resolve_note
from .reminders import mark_planned

LONGEST = 1440
UNSAFE = "That note is written in a way I can\u2019t change safely. Change it in Obsidian."
REPEATS = "It repeats. Only TaskNotes moves it on to its next day."


def _clock(value: str) -> str:
    return datetime.strptime(value, "%H:%M").strftime("%H:%M")


def _one(vault: Path, text: str, task: Mapping[str, Any], what: str, names: Mapping[str, str], now: datetime) -> dict[str, str | None]:
    kind, _, value = what.partition(":")
    if kind == "done":
        return tasks.done_fields(names, tasks.done_status(vault), resume.closing_day(now), text)
    if kind == "length" and value.isdecimal() and 1 <= int(value) <= LONGEST:
        return {names["timeEstimate"]: value}
    if kind not in ("day", "time") and what not in ("no-day", "no-time"):
        raise Told("I don\u2019t know that change. Nothing was changed.")
    if task.get("scheduled") and not tasks.has(text, names["scheduled"]):
        raise ValueError("the day is kept under another name")
    if what == "no-day":
        return {names["scheduled"]: None}
    had = tasks.local_time(task.get("scheduled"), now.tzinfo)
    if kind != "day" and not had:
        raise Told("It has no day yet.")
    if kind == "day":
        day, clock = date.fromisoformat(value[:10]), _clock(value[11:]) if len(value) > 10 else ""
        if day < now.date():
            raise Told("That day is over. Pick another one.")
        if not clock and had and not (day == now.date() and had[1] <= f"{now:%H:%M}"):
            clock = had[1]  # the hour it had, unless that has passed
    else:
        day, clock = had[0], _clock(value) if kind == "time" else ""
    return {names["scheduled"]: f'"{day}{"T" + clock if clock else ""}"'}


def _told(vault: Path, task: Mapping[str, Any], what: str, state_dir: Path, now: datetime) -> str:
    kind, _, value = what.partition(":")
    title = f"\u201c{task['title']}\u201d"
    if kind == "done":
        moved = goals.moved_by(vault, state_dir, tasks.names_of(task))
        return f"Done: {task['title']}." + (f" {' and '.join(moved)} moved forward." if moved else "")
    if kind == "day":
        day = date.fromisoformat(value[:10])
        return f"{title} is on {'today' if day == now.date() else tasks.short_day(day)}{', ' + value[11:] if len(value) > 10 else ''}."
    return {"let-go": f"Let go: {task['title']}. The note stays, archived.", "no-day": f"{title} has no day.", "no-time": f"{title} has no time.",
            "time": f"{title} is at {value}.", "length": f"{title} takes {value} minutes."}[kind]


# --- What follows ------------------------------------------------------------------
#
# The same wherever a task is changed: here, in the conversation, on the phone. What is written into the note is not shared
# on purpose: here a task keeps its hour when only the day changes, and a card in the conversation writes what it showed.
# `day`: the one it was put on, "" = none, None = it keeps the one it had.


def ends(over: bool, day: str | None, now: datetime) -> bool | None:
    """Whether the task is over (True) or waits for another day (False), so that it is not the started one any more."""
    return True if over else False if day is not None and day != now.date().isoformat() else None


def follow(state_dir: Path, row_id: str, now: datetime, *, over: bool = False, day: str | None = None) -> None:
    if (ended := ends(over, day, now)) is not None:
        resume.settle(state_dir, row_id, now, over=ended)
    if day:
        mark_planned(state_dir.parent, day)


def to_prepare(state_dir: Path, row_id: str, projects: Iterable[str], day: str | None, now: datetime) -> list[str]:
    """The task, when something to say should be ready for it: on today or tomorrow, in a language he said yes to."""
    soon = bool(day) and (date.fromisoformat(day) - now.date()).days <= 1
    return [row_id] if soon and prepare.load(state_dir)["allowed"].get(prepare.language(list(projects))) is True else []


def day_of(what: str) -> str | None:
    """The day a change puts its task on."""
    return "" if "no-day" in what.split() else next((part[4:14] for part in what.split() if part.startswith("day:")), None)


def change(vault: Path, task: Mapping[str, Any], what: str, state_dir: Path, now: datetime, *, at: datetime | None = None,
           keep: Callable[[dict[str, Any]], None] | None = None) -> str:
    """`task`: as the reader gave it just now. Says what happened. The way back is stored first. A change that was pressed
    earlier, on the phone, has the moment it was pressed (`at`) and keeps its way back elsewhere (`keep`), so that UNDO
    here never means one of those."""
    if task.get("recurrence"):
        raise Told(REPEATS)
    row_id, path, names = tasks.row_id(task), resolve_note(vault, task["path"]), tasks.field_names(vault)
    if path is None:
        raise Told("That note is gone.")
    stamp = now.isoformat(timespec="milliseconds")
    parts, day = what.split() or [""], day_of(what)
    over = parts[0] in ("done", "let-go")
    try:
        before = tasks.read_note(path)
        if what == "let-go":
            after = tasks.archive(before, names, tasks.archive_tag(vault), stamp)
        else:
            fields = {k: v for part in parts for k, v in _one(vault, before, task, part, names, at or now).items()}
            after = tasks.edit_note(before, {**fields, names["dateModified"]: f'"{stamp}"'})
    except ValueError as error:
        raise Told(UNSAFE) from error
    way = {"path": task["path"], "title": task["title"], "before": before, "after": after,
           "resume": resume.way_back(state_dir, row_id, now, ends(over, day, now))}
    if keep:
        keep(way)
    else:
        write_state(state_dir / "change.json", way)
    replace_file(path, after)
    follow(state_dir, row_id, now, over=over, day=day)
    return _told(vault, task, parts[0], state_dir, now)


def add(vault: Path, asked: Mapping[str, Any], state_dir: Path, now: datetime) -> tuple[str, str]:
    """A new task in the words of `text`: a loose end, or on the `day` with a `length` and a `project`, as he took it from
    a suggestion. Nobody is asked anything. Gives what to tell him, and its row ID."""
    words, day, length = str(asked["text"]), asked.get("day"), asked.get("length")
    text = " ".join(words.split())
    title = tasks.clean_title(text)
    if not title:
        raise Told("Write something first.")
    if day and (datetime.fromisoformat(day).date() < now.date() or not tasks.local_time(day, now.tzinfo)):
        raise Told("That day is over. Pick another one.")
    if length is not None and not (type(length) is int and 1 <= length <= LONGEST):
        raise Told("I don\u2019t know that length. Nothing was changed.")
    try:
        # What does not fit the name of a file stands in the note.
        note = tasks.create_task(vault, tasks.TaskProposal(title, day or None, length, asked.get("project") or None,
                                                           body="" if title == text.strip(" .") else words.strip()), created=now)
    except Refused as error:
        raise Told(f"You already have a task called \u201c{title}\u201d." if error.code == "task_exists" else UNSAFE) from error
    path = note.relative_to(vault).as_posix()
    write_state(state_dir / "change.json", {"path": path, "title": title, "before": None, "after": tasks.read_note(note)})
    follow(state_dir, "task:" + path, now, day=day[:10] if day else None)
    return (_told(vault, {"title": title}, f"day:{day}", state_dir, now) if day else f"\u201c{title}\u201d is in your list."), "task:" + path


def take_back(vault: Path, last: Mapping[str, Any], state_dir: Path, now: datetime) -> str:
    """`last`: the way back, as `change` or `add` stored it."""
    path = resolve_note(vault, last.get("path", ""))
    if path is None:
        raise Told("Nothing to undo.")
    if path.read_bytes() != last["after"].encode():
        raise Told("That note changed since, so I left it alone.")
    if last["before"] is None:
        path.unlink()
    else:
        replace_file(path, last["before"])
    resume.restore(state_dir, "task:" + last["path"], last.get("resume"), now)
    return f"Taken back: \u201c{last.get('title') or path.stem}\u201d."


def undo(vault: Path, state_dir: Path, now: datetime) -> str:
    told = take_back(vault, read_json(state_dir / "change.json", 8 * tasks.MAX_NOTE), state_dir, now)
    (state_dir / "change.json").unlink()
    return told

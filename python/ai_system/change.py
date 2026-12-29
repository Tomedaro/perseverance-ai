"""One change to one task, written when it is pressed: the same in every room of the panel (ADR 0024).

    done       finished, on the day the evening belongs to
    let-go     archived, as TaskNotes does it
    day:DATE   on that day, at the time it had
    no-day     among the loose ends
    length:N   how many minutes it takes

The last one can be taken back, until its note changes. A plan (KEEP THIS DAY) and an evening (CLOSE THE DAY) have an undo
of their own in day.py: they change several notes at once.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

from . import goals, resume, tasks
from .files import Refused, Told, read_json, replace_file, write_state
from .notes import resolve_note

LONGEST = 1440
UNSAFE = "That note is written in a way I can\u2019t change safely. Change it in Obsidian."
REPEATS = "It repeats. Only TaskNotes moves it on to its next day."


def _fields(vault: Path, text: str, task: Mapping[str, Any], what: str, names: Mapping[str, str], now: datetime) -> dict[str, str | None]:
    kind, _, value = what.partition(":")
    if kind == "done":
        return tasks.done_fields(names, tasks.done_status(vault), resume.closing_day(now), text)
    if kind == "length" and value.isdecimal() and 1 <= int(value) <= LONGEST:
        return {names["timeEstimate"]: value}
    if what != "no-day" and kind != "day":
        raise Told("I don\u2019t know that change. Nothing was changed.")
    if task.get("scheduled") and not tasks.has(text, names["scheduled"]):
        raise ValueError("the day is kept under another name")
    if what == "no-day":
        return {names["scheduled"]: None}
    day, had = date.fromisoformat(value), tasks.local_time(task.get("scheduled"), now.tzinfo)
    if day < now.date():
        raise Told("That day is over. Pick another one.")
    clock = had[1] if had and not (day == now.date() and had[1] <= f"{now:%H:%M}") else ""  # not at an hour that has passed
    return {names["scheduled"]: f'"{day}{"T" + clock if clock else ""}"'}


def _told(vault: Path, task: Mapping[str, Any], what: str, state_dir: Path, now: datetime) -> str:
    kind, _, value = what.partition(":")
    if kind == "done":
        moved = goals.moved_by(vault, state_dir, tasks.names_of(task))
        return f"Done: {task['title']}." + (f" {' and '.join(moved)} moved forward." if moved else "")
    return {"let-go": f"Let go: {task['title']}. The note stays, archived.", "no-day": f"\u201c{task['title']}\u201d is among the loose ends.",
            "length": f"\u201c{task['title']}\u201d takes {value} minutes."}.get(kind) or f"\u201c{task['title']}\u201d is on {tasks.short_day(date.fromisoformat(value))}."


def change(vault: Path, task: Mapping[str, Any], what: str, state_dir: Path, now: datetime) -> str:
    """`task`: as the reader gave it just now. Says what happened. The way back is stored first."""
    if task.get("recurrence"):
        raise Told(REPEATS)
    row_id, path, names = tasks.row_id(task), resolve_note(vault, task["path"]), tasks.field_names(vault)
    if path is None:
        raise Told("That note is gone.")
    stamp = now.isoformat(timespec="milliseconds")
    try:
        before = tasks.read_note(path)
        after = tasks.archive(before, names, tasks.archive_tag(vault), stamp) if what == "let-go" else \
            tasks.edit_note(before, {**_fields(vault, before, task, what, names, now), names["dateModified"]: f'"{stamp}"'})
    except ValueError as error:
        raise Told(UNSAFE) from error
    write_state(state_dir / "change.json", {"path": task["path"], "title": task["title"], "before": before, "after": after, "resume": resume.snapshot(state_dir, [row_id], now)})
    replace_file(path, after)
    if not what.startswith("length:"):  # a finished task has no place to come back to; a moved one keeps it
        resume.close_day(state_dir, {row_id: what if what in ("done", "let-go") else "tomorrow"}, {}, now)
    return _told(vault, task, what, state_dir, now)


def add(vault: Path, words: str, state_dir: Path, now: datetime) -> str:
    """A new loose end, as he wrote it. Nobody is asked anything."""
    text = " ".join(words.split())
    title = tasks.clean_title(text)
    if not title:
        raise Told("Write something first.")
    try:
        # What does not fit the name of a file stands in the note.
        note = tasks.create_task(vault, tasks.TaskProposal(title, body="" if title == text.strip(" .") else words.strip()), created=now)
    except Refused as error:
        raise Told(f"You already have a task called \u201c{title}\u201d." if error.code == "task_exists" else UNSAFE) from error
    write_state(state_dir / "change.json", {"path": note.relative_to(vault).as_posix(), "title": title, "before": None, "after": tasks.read_note(note)})
    return f"\u201c{title}\u201d is among the loose ends."


def undo(vault: Path, state_dir: Path, now: datetime) -> str:
    last = read_json(state_dir / "change.json", 8 * tasks.MAX_NOTE)
    path = resolve_note(vault, last.get("path", ""))
    if path is None:
        raise Told("Nothing to undo.")
    if path.read_bytes() != last["after"].encode():
        raise Told("That note changed since, so I left it alone.")
    if last["before"] is None:
        path.unlink()
    else:
        replace_file(path, last["before"])
    resume.restore(state_dir, last.get("resume"), now)
    (state_dir / "change.json").unlink()
    return f"Taken back: \u201c{last.get('title') or path.stem}\u201d."

"""What planning a day and talking about goals share: the private state, one counted question, and rows with a revision."""
from __future__ import annotations

import hashlib
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from . import home, tasks
from .files import Refused, Told, read_json, write_state
from .model import CHATGPT, DAILY_CALLS, Question
from .notes import resolve_note
from .reminders import marked_days
from .tasknotes_reader import read_snapshot


class State:
    """Local to the laptop: calls today, the days that were kept or closed, and what `undo` needs."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def write(self, name: str, value: dict[str, Any]) -> None:
        write_state(self.folder / name, value)

    def days(self, what: str) -> list[str]:
        return marked_days(self.folder.parent, what)

    def mark(self, what: str, day: str, on: bool = True) -> None:
        days = [d for d in self.days(what) if d != day] + [day] * on
        self.write("days.json", {**read_json(self.folder / "days.json"), what: days[-400:]})

    def count_call(self, question: Question) -> None:
        value, today = read_json(self.folder / "days.json"), date.today().isoformat()
        calls = value.get("calls", 0) if value.get("calls_day") == today else 0
        if calls >= DAILY_CALLS:
            raise Told(question.limit(DAILY_CALLS))
        self.write("days.json", {**value, "calls_day": today, "calls": calls + 1})

    def journal(self) -> dict[str, Any]:
        return read_json(self.folder / "undo.json", 64 * 1024 * 1024)  # it holds whole notes

    def set_journal(self, value: dict[str, Any]) -> None:
        self.write("undo.json", value)


def revision(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(vault: Path, now: datetime, state_dir: Path) -> tuple[dict[str, Any], Any]:
    """The snapshot, and a function that makes a row for the panel."""
    snapshot = read_snapshot(vault, now, state_dir=state_dir)
    if not snapshot["complete"]:
        raise Told(home.why_incomplete(snapshot))
    by_row = {tasks.row_id(t): t for t in snapshot["tasks"]}

    def row(id: str, **more: Any) -> dict[str, Any]:
        task, note = by_row.get(id), resolve_note(vault, id.partition(":")[2])
        fixed = task is None or note is None or bool(task.get("recurrence"))
        return {"id": id, "rev": "" if fixed else revision(note), "fixed": fixed, "dur": tasks.estimate(task),
                "dated": bool(task and task.get("scheduled")), "projects": tasks.projects_of(task),
                "due": (task.get("due") or "")[:10] if task else "", **more}
    return snapshot, row


def ask(question: Question, prompt: str, check: Callable[[Any], Any], model: Any, state: State, who: str = CHATGPT) -> Any:
    """One counted question. `check` takes what is usable from the answer; without an answer the user is told why."""
    state.count_call(question)
    try:
        return check(model.propose(prompt))
    except Refused as error:
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        raise Told(question.told(error.code, error.detail, who)) from error


def without_labels(text: str, called: Mapping[str, str]) -> str:
    """The labels are the prompt's, and other ones in the next prompt. A model was seen to write them to him all the same."""
    text = re.sub(r"\s*\(([A-Z]\d+(?:[\s,;/]+[A-Z]\d+)*)\)", lambda m: "" if set(re.findall(r"[A-Z]\d+", m[1])) <= set(called) else m[0], text)
    return re.sub(r"\b[A-Z]\d+\b", lambda m: f"“{called[m[0]]}”" if m[0] in called else m[0], text)

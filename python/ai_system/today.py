"""Read-only Today view (change 0010): what is planned now, and where to open it.

Pure core shared by the GTK shell and tests. It reads the vault only through the
pinned TaskNotes reader (plus one user-chosen note for its headings), never
writes the vault, never calls a model provider, and keeps its only state, one
remembered note, in a private local file.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable
from urllib.parse import quote
from zoneinfo import ZoneInfo

from .declared_intent_cli import build_tasknotes_situation
from .io_utils import atomic_write_json
from .planning import GOALS_NOTE
from .tasknotes_intent import normalize_tasknotes
from .tasknotes_reader import TaskNotesReadPolicy, read_tasknotes_snapshot

POINTER_VERSION = 1
MAX_POINTER_BYTES = 4096
MAX_PATH_CHARS = 1024
MAX_NOTE_BYTES = 1 << 20
MAX_HEADINGS = 200
MAX_TODAY_ROWS = 8
# Characters Obsidian treats as link syntax cannot address a heading.
_LINK_SYNTAX = re.compile(r"[#|^\[\]]")
_ATX = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*\Z")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


@dataclass(frozen=True)
class Target:
    """An approved destination: a vault-relative note, optionally one heading."""
    relative_note: str
    heading: str | None = None


@dataclass(frozen=True)
class Row:
    label: str
    when: str
    target: Target
    open_label: str


@dataclass(frozen=True)
class Pointer:
    label: str
    target: Target
    saved_at: str


@dataclass(frozen=True)
class PointerState:
    # none | valid | note_missing | heading_missing | invalid
    status: str
    pointer: Pointer | None = None


@dataclass(frozen=True)
class TodayView:
    # incomplete | now | choose | today | empty
    state: str
    rows: tuple[Row, ...]
    more: int
    goals: Target | None
    pointer: PointerState
    warnings: tuple[str, ...]


class NoteRejected(ValueError):
    """A picked file is not an allowed note."""


def default_state_dir() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return base / "perseverance-ai" / "today"


# --- Notes, headings and URIs ----------------------------------------------------

def _valid_relative(relative: Any) -> bool:
    if not isinstance(relative, str) or not relative or len(relative) > MAX_PATH_CHARS:
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in relative) or "\\" in relative:
        return False
    parts = PurePosixPath(relative).parts
    return (not relative.startswith("/") and relative.endswith(".md") and len(relative) > 3
            and all(part not in ("", ".", "..") for part in parts)
            and "/".join(parts) == relative)


def resolve_note(vault: Path, relative: str) -> Path | None:
    """Return the note's resolved path, or None when it is missing or not allowed."""
    if not _valid_relative(relative):
        return None
    try:
        root = Path(vault).resolve(strict=True)
        resolved = (root / relative).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    return resolved


def relative_from_picked(vault: Path, picked: str | Path) -> str:
    """Map a file chosen in the picker to a vault-relative note path."""
    try:
        root = Path(vault).resolve(strict=True)
        resolved = Path(picked).resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise NoteRejected("missing") from error
    if not resolved.is_relative_to(root):
        raise NoteRejected("outside_vault")
    relative = resolved.relative_to(root).as_posix()
    if not resolved.is_file() or not _valid_relative(relative):
        raise NoteRejected("not_a_note")
    return relative


def note_headings(path: Path) -> tuple[str, ...]:
    """ATX headings outside frontmatter and fenced code that can be link anchors."""
    with open(path, "rb") as stream:
        data = stream.read(MAX_NOTE_BYTES + 1)
    if len(data) > MAX_NOTE_BYTES:
        return ()
    lines = data.decode("utf-8", errors="replace").splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() in ("---", "..."):
                start = index + 1
                break
    headings: list[str] = []
    fence = ""
    for line in lines[start:]:
        marker = _FENCE.match(line)
        if fence:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = ""
            continue
        if marker:
            fence = marker.group(1)
            continue
        match = _ATX.match(line)
        if not match:
            continue
        text = match.group(2).strip()
        if text and not _LINK_SYNTAX.search(text) and text not in headings:
            headings.append(text)
            if len(headings) == MAX_HEADINGS:
                break
    return tuple(headings)


def vault_uri(vault: Path) -> str:
    return f"obsidian://open?vault={quote(Path(vault).name, safe='')}"


def target_uri(vault: Path, target: Target) -> str:
    """Obsidian URI from typed parts; the heading separator is percent-encoded."""
    if not _valid_relative(target.relative_note):
        raise ValueError("invalid note path")
    file = target.relative_note[:-3]
    if target.heading is not None:
        if not target.heading or _LINK_SYNTAX.search(target.heading):
            raise ValueError("invalid heading")
        file += "#" + target.heading
    return f"{vault_uri(vault)}&file={quote(file, safe='')}"


# --- Remembered note -------------------------------------------------------------

def _pointer_file(state_dir: Path) -> Path:
    return Path(state_dir) / "pointer.json"


def load_pointer(state_dir: Path, vault: Path) -> PointerState:
    path = _pointer_file(state_dir)
    try:
        with open(path, "rb") as stream:
            raw = stream.read(MAX_POINTER_BYTES + 1)
    except FileNotFoundError:
        return PointerState("none")
    except OSError:
        return PointerState("invalid")
    try:
        if len(raw) > MAX_POINTER_BYTES:
            raise ValueError("oversized")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("version") != POINTER_VERSION \
                or data.get("kind") != "obsidian_open":
            raise ValueError("schema")
        relative, anchor_kind, anchor = data.get("relative_note"), data.get("anchor_kind"), data.get("anchor")
        label, saved_at = data.get("label"), data.get("saved_at")
        if not _valid_relative(relative) or not isinstance(label, str) or not label \
                or not isinstance(saved_at, str) or not _DATE.match(saved_at[:10]):
            raise ValueError("fields")
        if anchor_kind is None and anchor is None:
            heading = None
        elif anchor_kind == "heading" and isinstance(anchor, str) and anchor \
                and not _LINK_SYNTAX.search(anchor):
            heading = anchor
        else:
            raise ValueError("anchor")
    except (ValueError, UnicodeError):
        return PointerState("invalid")
    pointer = Pointer(label=label, target=Target(relative, heading), saved_at=saved_at)
    note = resolve_note(vault, relative)
    if note is None:
        return PointerState("note_missing", pointer)
    if heading is not None:
        try:
            if heading not in note_headings(note):
                return PointerState("heading_missing", pointer)
        except OSError:
            return PointerState("note_missing", pointer)
    return PointerState("valid", pointer)


def save_pointer(state_dir: Path, vault: Path, target: Target, *, now: datetime) -> Pointer:
    """Remember one note; only an explicit Remember calls this."""
    if resolve_note(vault, target.relative_note) is None:
        raise NoteRejected("missing")
    target_uri(vault, target)  # validates the heading
    label = PurePosixPath(target.relative_note).stem
    pointer = Pointer(label=label, target=target, saved_at=now.isoformat(timespec="seconds"))
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(folder, 0o700)
    path = _pointer_file(folder)
    atomic_write_json(path, {
        "version": POINTER_VERSION, "kind": "obsidian_open",
        "relative_note": target.relative_note,
        "anchor_kind": "heading" if target.heading is not None else None,
        "anchor": target.heading, "label": label, "saved_at": pointer.saved_at,
    })
    os.chmod(path, 0o600)
    return pointer


def forget_pointer(state_dir: Path) -> None:
    _pointer_file(state_dir).unlink(missing_ok=True)


# --- View selection --------------------------------------------------------------

def _clock(epoch: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(epoch, zone).strftime("%H:%M")


def _destinations(snapshot: dict[str, Any]) -> tuple[dict[str, dict], dict[str, str]]:
    tasks = {str(task.get("id") or task["path"]): task for task in snapshot["tasks"]}
    blocks = {f"{block['path']}#{block['day']}#{block['id']}": block["path"]
              for block in snapshot["timeblocks"]}
    return tasks, blocks


def _row(candidate: dict[str, Any], tasks: dict[str, dict], blocks: dict[str, str],
         zone: ZoneInfo) -> Row | None:
    when = f"{_clock(candidate['valid_from_epoch'], zone)}–{_clock(candidate['valid_until_epoch'], zone)}"
    task = tasks.get(candidate.get("task_id") or "")
    if task is not None:
        return Row(candidate["label"], when, Target(task["path"]), "Open task note")
    block_note = blocks.get(candidate.get("identity") or "")
    if block_note is not None:
        return Row(candidate["label"], when, Target(block_note), "Open daily note")
    return None


def _distinct(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result = []
    for candidate in candidates:
        key = candidate.get("task_id") or candidate.get("identity") or candidate["label"]
        if key not in seen:
            seen.add(key)
            result.append(candidate)
    return result


def choose_view(snapshot: dict[str, Any], situation: dict[str, Any], *, as_of_epoch: int,
                timezone_name: str, goals: Target | None, pointer: PointerState) -> TodayView:
    """Pick the entry state from one snapshot and its Current Situation; recomputable."""
    warnings = tuple(situation.get("warnings", ()))

    def view(state: str, rows: list[Row] = (), more: int = 0) -> TodayView:
        return TodayView(state, tuple(rows), more, goals, pointer, warnings)

    if not situation["planning_source"]["complete"]:
        return view("incomplete")
    zone = ZoneInfo(timezone_name)
    tasks, blocks = _destinations(snapshot)
    intent = situation["declared_intent"]
    if intent["resolution_status"] == "resolved" and intent["source"] == "normalized_plan":
        row = _row(intent["candidates"][0], tasks, blocks, zone)
        return view("now", [row]) if row else view("incomplete")
    if intent["resolution_status"] == "ambiguous":
        rows = [_row(c, tasks, blocks, zone) for c in _distinct(intent["candidates"])]
        return view("choose", rows) if all(rows) else view("incomplete")

    today = datetime.fromtimestamp(as_of_epoch, zone).date().isoformat()
    candidates, _ = normalize_tasknotes(snapshot, as_of_epoch=as_of_epoch, timezone=timezone_name)
    later = sorted((c for c in candidates
                    if c["valid_until_epoch"] > as_of_epoch
                    and datetime.fromtimestamp(c["valid_from_epoch"], zone).date().isoformat() == today),
                   key=lambda c: (c["valid_from_epoch"], c["label"]))
    timed = [row for row in (_row(c, tasks, blocks, zone) for c in _distinct(later)) if row]
    all_day: list[Row] = []
    listed = {row.target.relative_note for row in timed}
    for entry in snapshot["entries"]:
        if entry.get("type") not in ("scheduled", "recurring") or entry.get("allDay") is not True \
                or entry.get("isCompleted") or entry.get("isSkipped"):
            continue
        day = entry.get("instanceDate") or entry.get("start")
        task = tasks.get(str(entry.get("taskId") or ""))
        if day != today or task is None or task.get("archived") is True or task["path"] in listed:
            continue
        listed.add(task["path"])
        all_day.append(Row(task["title"], "Today", Target(task["path"]), "Open task note"))
    rows = all_day + timed
    if not rows:
        return view("empty")
    return view("today", rows[:MAX_TODAY_ROWS], max(0, len(rows) - MAX_TODAY_ROWS))


def read_today(vault: Path, *, as_of_epoch: int, timezone_name: str, state_dir: Path,
               read_policy: TaskNotesReadPolicy = TaskNotesReadPolicy()) -> TodayView:
    vault = Path(vault)
    snapshot = read_tasknotes_snapshot(vault, as_of_epoch=as_of_epoch,
                                       timezone_name=timezone_name, policy=read_policy)
    situation = build_tasknotes_situation(vault, as_of_epoch=as_of_epoch, timezone_name=timezone_name,
                                          read_policy=read_policy, snapshot=snapshot)
    goals = Target(GOALS_NOTE) if resolve_note(vault, GOALS_NOTE) else None
    return choose_view(snapshot, situation, as_of_epoch=as_of_epoch, timezone_name=timezone_name,
                       goals=goals, pointer=load_pointer(state_dir, vault))


# --- Actions ---------------------------------------------------------------------

class Session:
    """Selection and opening for one displayed view; the GTK shell only renders it."""

    def __init__(self, vault: Path, view: TodayView, launch: Callable[[str], None]):
        self.vault = Path(vault)
        self.view = view
        self.launch = launch
        self.selected: int | None = 0 if view.state == "now" else None

    def select(self, index: int | None) -> None:
        if index is not None and not 0 <= index < len(self.view.rows):
            return
        self.selected = index

    def activate(self) -> str | None:
        """Enter: open the selected row; with nothing selected, do nothing."""
        if self.view.state not in ("now", "choose", "today") or self.selected is None:
            return None
        return self.open(self.view.rows[self.selected].target)

    def open(self, target: Target) -> str:
        """Dispatch the URI; raises when the desktop refuses it. A dispatch is not a start."""
        uri = target_uri(self.vault, target)
        self.launch(uri)
        return uri

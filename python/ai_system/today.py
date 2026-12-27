"""Today view selection and Start kits (changes 0010, 0013, 0014).

Pure core shared by the home panel engine (`home.py`), the planner and tests. It reads the
vault only through the pinned TaskNotes reader (plus user-chosen notes for their headings and
names), never writes the vault, never calls a model provider, and keeps its only state
(user-approved Start kits) in a private local file.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping, Protocol
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

from .io_utils import atomic_write_json
from .tasknotes_intent import normalize_tasknotes

MAX_PATH_CHARS = 1024
MAX_NOTE_BYTES = 1 << 20
MAX_HEADINGS = 200
MAX_TODAY_ROWS = 8
# Characters Obsidian treats as link syntax cannot address a heading.
_LINK_SYNTAX = re.compile(r"[#|^\[\]]")
_ATX = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*\Z")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")

KITS_VERSION = 1
MAX_KITS = 100
MAX_KITS_BYTES = 256 * 1024
MAX_KIT_STEPS = 5
MAX_WORKSPACE = 10
WINDOW_WAIT_SECONDS = 6  # for a new browser window, before a page is opened in it
BUSY_PASSES = 5  # settle passes before an application that opened no new window gives its latest one
MAX_KIT_NAME = 120
MAX_URL = 2048
MAX_VAULT_NOTES = 50_000
START_GUARD_SECONDS = 10
STEP_KINDS = ("note", "app", "link", "hint")
HINTS = {"dictation": "Super+C dictates; you'll see what you said."}
_DESKTOP_ID = re.compile(r"[A-Za-z0-9._-]{1,200}\.desktop\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Target:
    """An approved destination: a vault-relative note, optionally one heading."""
    relative_note: str
    heading: str | None = None


@dataclass(frozen=True)
class Step:
    """One resolved Start step. `target` is a note path, desktop-entry ID, https URL or hint ID."""
    kind: str
    target: str
    label: str
    heading: str | None = None
    via: str | None = None


@dataclass(frozen=True)
class Kit:
    """What Start opens for the tasks of some projects or, with `note`, for one task. No steps: nothing, as the user chose."""
    projects: tuple[str, ...]
    steps: tuple[Step, ...]
    note: str = ""
    workspace: int = 0  # 0: a fresh one

    @property
    def opens(self) -> str:
        return " · ".join(step.label for step in self.steps if step.kind != "hint")


@dataclass(frozen=True)
class Row:
    label: str
    when: str
    target: Target
    open_label: str
    kit: Kit | None = None


@dataclass(frozen=True)
class TodayView:
    # incomplete | now | choose | today | empty
    state: str
    rows: tuple[Row, ...]
    more: int
    warnings: tuple[str, ...]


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


# --- Start kits (change 0013) ----------------------------------------------------

@dataclass(frozen=True)
class DesktopApp:
    app_id: str
    name: str
    wm_class: str = ""

    @property
    def window_class(self) -> str:
        """The class of its windows, casefolded; HyprDesktop.windows looks for the same one."""
        return (self.wm_class or self.app_id.removesuffix(".desktop")).casefold()


def _parse_desktop_entry(path: Path) -> dict[str, str]:
    try:
        with open(path, "rb") as stream:
            text = stream.read(64 * 1024).decode("utf-8", errors="replace")
    except OSError:
        return {}
    fields: dict[str, str] = {}
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line
        elif section == "[Desktop Entry]" and "=" in line:
            key, _, value = line.partition("=")
            fields.setdefault(key.strip(), value.strip())
    return fields


def installed_apps(data_dirs: list[Path] | None = None) -> dict[str, DesktopApp]:
    """Visible desktop applications by desktop-entry ID, first XDG match wins (no execution)."""
    if data_dirs is None:
        home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
        dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
        data_dirs = [Path(home), *(Path(d) for d in dirs.split(":") if d)]
    apps: dict[str, DesktopApp] = {}
    for base in data_dirs:
        root = base / "applications"
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.desktop")):
            relative = path.relative_to(root)
            app_id = "-".join(relative.parts)
            if app_id in apps or len(relative.parts) > 3 or not _DESKTOP_ID.match(app_id):
                continue
            fields = _parse_desktop_entry(path)
            if fields.get("Type") != "Application" or fields.get("NoDisplay") == "true" \
                    or fields.get("Hidden") == "true" or not fields.get("Name"):
                apps[app_id] = DesktopApp(app_id, "")  # shadows later duplicates, never matched by name
                continue
            apps[app_id] = DesktopApp(app_id, fields["Name"][:MAX_KIT_NAME], fields.get("StartupWMClass", ""))
    return {key: app for key, app in apps.items() if app.name}


def apps_of_classes(classes: list[str], apps: Mapping[str, DesktopApp]) -> list[DesktopApp]:
    """The applications these windows belong to. A window no application claims cannot be opened again, so it is left out."""
    by_class: dict[str, DesktopApp] = {}
    for app in sorted(apps.values(), key=lambda a: a.app_id.removesuffix(".desktop").casefold() != a.window_class):
        by_class.setdefault(app.window_class, app)
    return [by_class[c] for c in classes if c in by_class]


def _safe_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > MAX_KIT_NAME or _CONTROL.search(value) or "[[" in value or "]]" in value:
        return None
    return value


def _https(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) > MAX_URL or _CONTROL.search(value) or any(c.isspace() for c in value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    return value if parts.scheme == "https" and parts.hostname else None


def _vault_notes(vault: Path) -> list[str]:
    """Vault-relative Markdown paths, skipping dot-folders; names only, no content."""
    root = Path(vault).resolve(strict=True)
    found: list[str] = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if name.endswith(".md"):
                found.append((Path(folder) / name).relative_to(root).as_posix())
                if len(found) >= MAX_VAULT_NOTES:
                    return found
    return found


def resolve_kit(raw: Any, *, user_texts: list[str], vault: Path,
                apps: Mapping[str, DesktopApp]) -> tuple[Kit | None, list[str]]:
    """Turn a model's kit proposal into local, typed steps. Only names and URLs the user typed count."""
    problems: list[str] = []
    if not isinstance(raw, dict) or set(raw) - {"project", "steps"}:
        return None, ["start kit: invalid shape"]
    project = _safe_name(raw.get("project"))
    if project is None:
        return None, ["start kit: invalid project"]
    typed = [text for text in user_texts if isinstance(text, str)]
    folded = [text.casefold() for text in typed]

    def said(value: str) -> bool:
        return any(value.casefold() in text for text in folded)

    def app_named(value: Any) -> DesktopApp | None:
        name = _safe_name(value)
        if name is None or not said(name):
            return None
        matches = [app for app in apps.values() if app.name.casefold() == name.casefold()]
        return matches[0] if len(matches) == 1 else None

    notes: list[str] | None = None
    steps: list[Step] = []
    raw_steps = raw.get("steps")
    for item in raw_steps if isinstance(raw_steps, list) else []:
        if len(steps) >= MAX_KIT_STEPS:
            problems.append("start kit: too many steps; extra ignored")
            break
        if not isinstance(item, dict) or set(item) - {"kind", "value", "heading", "via"} \
                or item.get("kind") not in STEP_KINDS:
            problems.append("start kit: invalid step")
            continue
        kind, value = item["kind"], item.get("value")
        if kind == "hint":
            if value in HINTS:
                steps.append(Step("hint", value, "dictation hint"))
            else:
                problems.append("start kit: unknown hint")
        elif kind == "app":
            app = app_named(value)
            if app is None:
                problems.append(f"start kit: no single installed app named in your message: {str(value)[:60]}")
            else:
                steps.append(Step("app", app.app_id, app.name))
        elif kind == "link":
            url = _https(value)
            via = app_named(item.get("via")) if item.get("via") is not None else None
            if url is None or not any(url in text for text in typed):
                problems.append("start kit: link must be an https URL from your message")
            elif item.get("via") is not None and via is None:
                problems.append(f"start kit: no single installed app named in your message: {str(item['via'])[:60]}")
            else:
                host = urlsplit(url).hostname or url
                steps.append(Step("link", url, via.name if via else host, via=via.app_id if via else None))
        else:
            name = _safe_name(value)
            matches: list[str] = []
            if name is not None and said(name):
                if notes is None:
                    notes = _vault_notes(vault)
                key = name.casefold().removesuffix(".md")
                matches = [n for n in notes
                           if n.casefold().removesuffix(".md") == key or PurePosixPath(n).stem.casefold() == key]
            if len(matches) != 1:
                problems.append(f"start kit: no single vault note named in your message: {str(value)[:60]}")
                continue
            heading = None
            if item.get("heading") is not None:
                wanted = _safe_name(item["heading"])
                found = [h for h in note_headings(resolve_note(vault, matches[0]))
                         if wanted and said(wanted) and h.casefold() == wanted.casefold()]
                if len(found) != 1:
                    problems.append(f"start kit: heading not found in {PurePosixPath(matches[0]).stem}")
                    continue
                heading = found[0]
            label = PurePosixPath(matches[0]).stem + (f" › {heading}" if heading else "")
            steps.append(Step("note", matches[0], label, heading=heading))
    if not steps:
        return None, problems or ["start kit: no usable steps"]
    return Kit((project,), tuple(steps)), problems


def _kits_file(state_dir: Path) -> Path:
    return Path(state_dir) / "kits.json"


def _step_from_json(data: Any) -> Step:
    if not isinstance(data, dict) or set(data) != {"kind", "target", "label", "heading", "via"}:
        raise ValueError("step")
    kind, target, label, heading, via = (data[k] for k in ("kind", "target", "label", "heading", "via"))
    if kind not in STEP_KINDS or not isinstance(label, str) or not label or len(label) > 2 * MAX_KIT_NAME:
        raise ValueError("step")
    ok = {
        "note": _valid_relative(target) and (heading is None or (isinstance(heading, str) and heading
                                                                  and not _LINK_SYNTAX.search(heading))),
        "app": isinstance(target, str) and bool(_DESKTOP_ID.match(target)) and heading is None,
        "link": _https(target) is not None and heading is None,
        "hint": target in HINTS and heading is None,
    }[kind]
    if not ok or (via is not None and (kind != "link" or not isinstance(via, str) or not _DESKTOP_ID.match(via))):
        raise ValueError("step")
    return Step(kind, target, label, heading=heading, via=via)


def _kit_to_json(kit: Kit, saved_at: str) -> dict[str, Any]:
    return {"projects": list(kit.projects), "saved_at": saved_at, **({"note": kit.note} if kit.note else {}),
            **({"workspace": kit.workspace} if kit.workspace else {}),
            "steps": [{"kind": s.kind, "target": s.target, "label": s.label, "heading": s.heading, "via": s.via}
                      for s in kit.steps]}


def _read_kits_file(state_dir: Path) -> list[dict[str, Any]]:
    """Stored kits as raw records; an unreadable or invalid file holds no kits."""
    try:
        with open(_kits_file(state_dir), "rb") as stream:
            raw = stream.read(MAX_KITS_BYTES + 1)
        if len(raw) > MAX_KITS_BYTES:
            return []
        data = json.loads(raw)
    except (OSError, ValueError, UnicodeError):
        return []
    if not isinstance(data, dict) or data.get("version") != KITS_VERSION or not isinstance(data.get("kits"), list):
        return []
    return [record for record in data["kits"][:MAX_KITS] if isinstance(record, dict)]


def _note_key(note: str) -> str:
    return "\0" + note  # a project name cannot contain this character


def load_kits(state_dir: Path) -> dict[str, Kit]:
    """Kits by case-folded project name, or by note. A kit with any invalid part is dropped, never partly used."""
    kits: dict[str, Kit] = {}
    for record in _read_kits_file(state_dir):
        try:
            projects, steps, note = record.get("projects"), record.get("steps"), record.get("note", "")
            if not isinstance(projects, list) or not isinstance(steps, list) or len(steps) > MAX_KIT_STEPS:
                raise ValueError("kit")
            names = tuple(_safe_name(p) for p in projects)
            if None in names or bool(names) == bool(note) or (note and not _valid_relative(note)):
                raise ValueError("kit")
            workspace = record.get("workspace", 0)
            if type(workspace) is not int or not 0 <= workspace <= MAX_WORKSPACE:
                raise ValueError("kit")
            kit = Kit(names, tuple(_step_from_json(step) for step in steps), note, workspace)
        except ValueError:
            continue
        for key in [_note_key(note)] if note else [name.casefold() for name in names]:
            kits.setdefault(key, kit)
    return kits


def save_kit(state_dir: Path, kit: Kit, *, now: datetime, forget_note: str = "") -> None:
    """Store an approved kit, replacing any kit for the same project or task; only an explicit yes calls this.

    `forget_note`: the task whose own kit the new one also replaces.
    """
    names, notes = {p.casefold() for p in kit.projects}, [n for n in (kit.note, forget_note) if n]
    kept = [r for r in _read_kits_file(state_dir)
            if not (isinstance(r.get("projects"), list)
                    and names & {p.casefold() for p in r["projects"] if isinstance(p, str)}) and r.get("note") not in notes]
    records = [*kept, _kit_to_json(kit, now.isoformat(timespec="seconds"))][-MAX_KITS:]
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(folder, 0o700)
    atomic_write_json(_kits_file(folder), {"version": KITS_VERSION, "kits": records})
    os.chmod(_kits_file(folder), 0o600)


def kit_for(task: Mapping[str, Any] | None, kits: Mapping[str, Kit]) -> Kit | None:
    """The task's own kit, else that of its first project with one."""
    if task and _note_key(str(task.get("path"))) in kits:
        return kits[_note_key(str(task.get("path")))]
    projects = task.get("projects") if task else None
    for project in projects if isinstance(projects, list) else []:
        if isinstance(project, str) and project.casefold() in kits:
            return kits[project.casefold()]
    return None


# --- View selection --------------------------------------------------------------

def _clock(epoch: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(epoch, zone).strftime("%H:%M")


def _destinations(snapshot: dict[str, Any]) -> tuple[dict[str, dict], dict[str, str]]:
    tasks = {str(task.get("id") or task["path"]): task for task in snapshot["tasks"]}
    blocks = {f"{block['path']}#{block['day']}#{block['id']}": block["path"]
              for block in snapshot["timeblocks"]}
    return tasks, blocks


def _row(candidate: dict[str, Any], tasks: dict[str, dict], blocks: dict[str, str],
         zone: ZoneInfo, kits: Mapping[str, Kit]) -> Row | None:
    when = f"{_clock(candidate['valid_from_epoch'], zone)}–{_clock(candidate['valid_until_epoch'], zone)}"
    task = tasks.get(candidate.get("task_id") or "")
    if task is not None:
        return Row(candidate["label"], when, Target(task["path"]), "Open task note", kit_for(task, kits))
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
                timezone_name: str, kits: Mapping[str, Kit] | None = None) -> TodayView:
    """Pick the entry state from one snapshot and its Current Situation; recomputable."""
    warnings = tuple(situation.get("warnings", ()))

    def view(state: str, rows: list[Row] = (), more: int = 0) -> TodayView:
        return TodayView(state, tuple(rows), more, warnings)

    if not situation["planning_source"]["complete"]:
        return view("incomplete")
    zone = ZoneInfo(timezone_name)
    tasks, blocks = _destinations(snapshot)
    kits = kits or {}
    intent = situation["declared_intent"]
    if intent["resolution_status"] == "resolved" and intent["source"] == "normalized_plan":
        row = _row(intent["candidates"][0], tasks, blocks, zone, kits)
        return view("now", [row]) if row else view("incomplete")
    if intent["resolution_status"] == "ambiguous":
        rows = [_row(c, tasks, blocks, zone, kits) for c in _distinct(intent["candidates"])]
        return view("choose", rows) if all(rows) else view("incomplete")

    today = datetime.fromtimestamp(as_of_epoch, zone).date().isoformat()
    candidates, _ = normalize_tasknotes(snapshot, as_of_epoch=as_of_epoch, timezone=timezone_name)
    later = sorted((c for c in candidates
                    if c["valid_until_epoch"] > as_of_epoch
                    and datetime.fromtimestamp(c["valid_from_epoch"], zone).date().isoformat() == today),
                   key=lambda c: (c["valid_from_epoch"], c["label"]))
    timed = [row for row in (_row(c, tasks, blocks, zone, kits) for c in _distinct(later)) if row]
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
        all_day.append(Row(task["title"], "Today", Target(task["path"]), "Open task note", kit_for(task, kits)))
    rows = all_day + timed
    if not rows:
        return view("empty")
    return view("today", rows[:MAX_TODAY_ROWS], max(0, len(rows) - MAX_TODAY_ROWS))


# --- Actions ---------------------------------------------------------------------

@dataclass(frozen=True)
class Window:
    address: str
    workspace: str


class Desktop(Protocol):
    """What Start may do on the desktop; implementations raise RuntimeError on failure."""

    def active_workspace(self) -> str: ...

    def enter_empty_workspace(self) -> str: ...

    def go_to(self, workspace: str) -> None: ...

    def focus(self, address: str) -> None: ...

    def handler_for(self, scheme: str) -> str | None: ...

    def windows(self, app_id: str) -> list[Window]: ...  # the most recently used first

    def classes_on(self, workspace: str) -> list[str]: ...

    def single_window(self, app_id: str) -> bool: ...  # the application says it has one main window

    def move(self, address: str, workspace: str) -> None: ...

    def open_uri(self, uri: str, app_id: str | None) -> None: ...

    def launch_app(self, app_id: str) -> None: ...

    def notify(self, text: str) -> None: ...


@dataclass(frozen=True)
class StartResult:
    ran: bool  # False: a repeated press inside the guard window
    failed: tuple[Step, ...] = ()
    workspace_failed: bool = False


class Session:
    """Selection, opening and Start for one displayed view; the home panel only renders it.

    An application that is open elsewhere with one window is moved to the task. With several, they stay where they are
    and a new one is opened (change 0024). Obsidian and applications with one main window are moved whole.
    """

    def __init__(self, vault: Path, view: TodayView, launch: Callable[[str], None],
                 desktop: Desktop | None = None, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.vault = Path(vault)
        self.view = view
        self.launch = launch
        self.desktop = desktop
        self.clock = clock
        self.sleep = sleep
        self.workspace: str | None = None
        self._started: dict[int, float] = {}
        self._known: dict[str, set[str]] = {}  # by application: windows it had before, or that were moved already
        self._busy: set[str] = set()  # applications whose windows stayed elsewhere and that owe a new one
        self._opening: set[str] = set()  # applications that were closed until a page was opened in them
        self._pages: set[str] = set()  # applications that a page of this kit opens anyway
        self._passes = 0
        self.selected: int | None = 0 if view.state == "now" else None

    def select(self, index: int | None) -> None:
        if index is not None and not 0 <= index < len(self.view.rows):
            return
        self.selected = index

    def activate(self) -> str | StartResult | None:
        """Enter: Start the selected row if it has a kit, else open it; nothing selected, nothing happens."""
        if self.view.state not in ("now", "choose", "today") or self.selected is None:
            return None
        row = self.view.rows[self.selected]
        if row.kit is not None and self.desktop is not None:
            return self.start(self.selected)
        return self.open(row.target)

    def open(self, target: Target) -> str:
        """Dispatch the URI; raises when the desktop refuses it. A dispatch is not a start."""
        uri = target_uri(self.vault, target)
        self.launch(uri)
        return uri

    def start(self, index: int) -> StartResult:
        """The kit's workspace or a fresh one, then its steps in order. Navigation only: no outcome is recorded."""
        kit = self.view.rows[index].kit
        if kit is None or self.desktop is None:
            raise ValueError("no start kit")
        now = self.clock()
        if now - self._started.get(index, float("-inf")) < START_GUARD_SECONDS:
            return StartResult(ran=False)
        self._started[index] = now
        try:
            if kit.workspace:
                self.desktop.go_to(str(kit.workspace))
                self.workspace = str(kit.workspace)
            else:
                self.workspace = self.desktop.enter_empty_workspace()
            workspace_failed = False
        except RuntimeError:
            self.workspace, workspace_failed = None, True
        return StartResult(True, self.run_steps(kit.steps), workspace_failed)

    def retry(self, index: int, steps: tuple[Step, ...], workspace: str | None) -> StartResult:
        """Rerun only the failed steps of a Start, on the task workspace when it is known."""
        kit = self.view.rows[index].kit
        if kit is None or self.desktop is None:
            raise ValueError("no start kit")
        self.workspace = workspace
        return StartResult(True, self.run_steps(steps))

    def _gather(self, app_id: str, *, whole: bool = False) -> str:
        """ "here": the application is on the task's workspace now; "closed": it has no window; "busy": it needs a new one."""
        windows = self.desktop.windows(app_id)
        self._known.setdefault(app_id, set()).update(w.address for w in windows)
        if not windows:
            return "closed"
        if any(w.workspace == self.workspace for w in windows):
            return "here"
        if not whole and len(windows) > 1 and not self.desktop.single_window(app_id):
            self._busy.add(app_id)
            return "busy"
        for window in windows:
            self.desktop.move(window.address, self.workspace)
        return "here"

    def _fetch_new(self, app_id: str) -> bool:
        """Pull windows that appeared since to the task's workspace, each once: later the user may move them."""
        new = [w for w in self.desktop.windows(app_id) if w.address not in self._known[app_id]]
        for window in new:
            if window.workspace != self.workspace:
                self.desktop.move(window.address, self.workspace)
            self._known[app_id].add(window.address)
        if new:
            self._busy.discard(app_id)
            self._opening.discard(app_id)
        return bool(new)

    def _await_window(self, app_id: str) -> None:
        for _ in range(WINDOW_WAIT_SECONDS * 5):
            if self._fetch_new(app_id):
                return
            self.sleep(0.2)

    def settle(self) -> None:
        """After Start, pull late windows of the kit's apps to the task workspace.

        Hyprland's initial-workspace tracking puts a newly started app's first window on the
        workspace the launcher ran from, often seconds after launch; the caller repeats this
        briefly. Best effort: a refused move is retried by the next pass.
        """
        if self.desktop is None or not self.workspace:
            return
        self._passes += 1
        for app_id in self._known:
            try:
                if not self._fetch_new(app_id) and app_id in self._busy and self._passes >= BUSY_PASSES:
                    self.desktop.move(self.desktop.windows(app_id)[0].address, self.workspace)
                    self._busy.discard(app_id)
            except (RuntimeError, IndexError):
                continue

    def run_steps(self, steps: tuple[Step, ...]) -> tuple[Step, ...]:
        """Run steps (hints last); returns the failed ones so only those can be retried."""
        self._pages = {self._browser(s) for s in steps if s.kind == "link"} - {None}
        failed = []
        for step in sorted(steps, key=lambda s: s.kind == "hint"):
            try:
                self._run(step)
            except (RuntimeError, ValueError, OSError):
                failed.append(step)
        return tuple(failed)

    def _browser(self, step: Step) -> str | None:
        return step.via or self.desktop.handler_for("https")

    def _use_own_window(self, app_id: str) -> None:
        """On a workspace the user chose, the browser may have been there already, and used elsewhere since."""
        windows = self.desktop.windows(app_id)
        if windows and windows[0].workspace != self.workspace:
            self.desktop.focus(next(w.address for w in windows if w.workspace == self.workspace))
            self.sleep(0.2)  # for the browser to notice

    def _run(self, step: Step) -> None:
        desktop, workspace = self.desktop, self.workspace
        if step.kind == "note":
            note = resolve_note(self.vault, step.target)
            if note is None or (step.heading and step.heading not in note_headings(note)):
                raise ValueError("note or heading missing")
            handler = desktop.handler_for("obsidian")
            if handler and workspace:
                self._gather(handler, whole=True)
            desktop.open_uri(target_uri(self.vault, Target(step.target, step.heading)), None)
        elif step.kind == "app":
            if step.target in self._pages or (workspace and self._gather(step.target) == "here"):
                return
            desktop.launch_app(step.target)
        elif step.kind == "link":
            app_id = self._browser(step)
            if app_id and workspace:
                # A page goes to the browser's latest window, so the task's own window has to exist and be the latest.
                if app_id in self._opening:
                    self._await_window(app_id)
                found = self._gather(app_id)
                if found == "busy":
                    desktop.launch_app(app_id)
                    self._await_window(app_id)
                elif found == "closed":
                    self._opening.add(app_id)
                else:
                    self._use_own_window(app_id)
            desktop.open_uri(step.target, step.via)
        else:
            desktop.notify(HINTS[step.target])

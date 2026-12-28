"""What START opens for the tasks of a project, or for one task: applications and pages the user approved.

Kept in the panel's private state, `today/kits.json`. A kit with any invalid part is dropped, never partly used.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

from .files import read_json, write_state
from .notes import valid_relative

MAX_KITS = 100
MAX_KIT_STEPS = 5
MAX_WORKSPACE = 10
MAX_KIT_NAME = 120
MAX_URL = 2048
_DESKTOP_ID = re.compile(r"[A-Za-z0-9._-]{1,200}\.desktop\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Step:
    """One thing START opens."""
    kind: str  # "app" or "link"
    target: str  # desktop-entry ID, or https URL
    label: str


@dataclass(frozen=True)
class Kit:
    """What Start opens for the tasks of some projects or, with `note`, for one task. No steps: nothing, as the user chose."""
    projects: tuple[str, ...]
    steps: tuple[Step, ...]
    note: str = ""
    workspace: int = 0  # 0: a fresh one

    @property
    def opens(self) -> str:
        return " · ".join(step.label for step in self.steps)


@dataclass(frozen=True)
class DesktopApp:
    app_id: str
    name: str
    wm_class: str = ""

    @property
    def window_class(self) -> str:
        """The class of its windows, casefolded; HyprDesktop.windows looks for the same one."""
        return (self.wm_class or self.app_id.removesuffix(".desktop")).casefold()


def apps_of_classes(classes: list[str], apps: Mapping[str, DesktopApp]) -> list[DesktopApp]:
    """The applications these windows belong to. A window no application claims cannot be opened again, so it is left out."""
    by_class: dict[str, DesktopApp] = {}
    for app in sorted(apps.values(), key=lambda a: a.app_id.removesuffix(".desktop").casefold() != a.window_class):
        by_class.setdefault(app.window_class, app)
    return [by_class[c] for c in classes if c in by_class]


def safe_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > MAX_KIT_NAME or _CONTROL.search(value) or "[[" in value or "]]" in value:
        return None
    return value


def https(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) > MAX_URL or _CONTROL.search(value) or any(c.isspace() for c in value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    return value if parts.scheme == "https" and parts.hostname else None


def _step_from_json(data: Any) -> Step:
    kind, target, label = (data[k] for k in ("kind", "target", "label"))
    if not isinstance(label, str) or not 0 < len(label) <= MAX_KIT_NAME:
        raise ValueError("label")
    if not (kind == "app" and isinstance(target, str) and _DESKTOP_ID.match(target) or kind == "link" and https(target)):
        raise ValueError("step")
    return Step(kind, target, label)


def _kit_to_json(kit: Kit, saved_at: str) -> dict[str, Any]:
    return {"projects": list(kit.projects), "saved_at": saved_at, **({"note": kit.note} if kit.note else {}),
            **({"workspace": kit.workspace} if kit.workspace else {}),
            "steps": [{"kind": s.kind, "target": s.target, "label": s.label} for s in kit.steps]}


def _note_key(note: str) -> str:
    return "\0" + note  # a project name cannot contain this character


def _read(state_dir: Path) -> list[dict[str, Any]]:
    kits = read_json(state_dir / "kits.json").get("kits")
    return [record for record in kits if isinstance(record, dict)] if isinstance(kits, list) else []


def load_kits(state_dir: Path) -> dict[str, Kit]:
    """Kits by case-folded project name, or by note. A kit with any invalid part is dropped, never partly used."""
    kits: dict[str, Kit] = {}
    for record in _read(state_dir):
        projects, steps, note, workspace = (record.get(k, d) for k, d in (("projects", []), ("steps", []), ("note", ""), ("workspace", 0)))
        try:
            names = tuple(safe_name(p) for p in projects)
            if None in names or bool(names) == bool(note) or (note and not valid_relative(note)) or len(steps) > MAX_KIT_STEPS \
                    or type(workspace) is not int or not 0 <= workspace <= MAX_WORKSPACE:
                continue
            kit = Kit(names, tuple(_step_from_json(step) for step in steps), note, workspace)
        except (KeyError, TypeError, ValueError):
            continue
        for key in [_note_key(note)] if note else [name.casefold() for name in names]:
            kits.setdefault(key, kit)
    return kits


def save_kit(state_dir: Path, kit: Kit, *, now: datetime, forget_note: str = "") -> None:
    """Store an approved kit, replacing any kit for the same project or task; only an explicit yes calls this.

    `forget_note`: the task whose own kit the new one also replaces.
    """
    names, notes = {p.casefold() for p in kit.projects}, {n for n in (kit.note, forget_note) if n}
    kept = [r for r in _read(state_dir) if not names & {p.casefold() for p in r.get("projects", [])} and r.get("note") not in notes]
    write_state(state_dir / "kits.json", {"version": 1, "kits": [*kept, _kit_to_json(kit, now.isoformat(timespec="seconds"))][-MAX_KITS:]})


def kit_for(task: Mapping[str, Any] | None, kits: Mapping[str, Kit]) -> Kit | None:
    """The task's own kit, else that of its first project with one."""
    keys = [_note_key(task["path"]), *(p.casefold() for p in task.get("projects") or [])] if task else []
    return next((kits[key] for key in keys if key in kits), None)

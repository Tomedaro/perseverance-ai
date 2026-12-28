"""What START opens for the tasks of a project, or for one task: applications, pages and notes the user approved.

Kept in the panel's private state, `today/kits.json`. A kit with any invalid part is dropped, never partly used.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Mapping
from urllib.parse import urlsplit

from .files import read_json, write_state
from .notes import LINK_SYNTAX, note_headings, resolve_note, valid_relative

MAX_KITS = 100
MAX_KIT_STEPS = 5
MAX_WORKSPACE = 10
MAX_KIT_NAME = 120
MAX_URL = 2048
MAX_VAULT_NOTES = 50_000
STEP_KINDS = ("note", "app", "link", "hint")
HINTS = {"dictation": "Super+C dictates; you'll see what you said."}
_DESKTOP_ID = re.compile(r"[A-Za-z0-9._-]{1,200}\.desktop\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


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
    project = safe_name(raw.get("project"))
    if project is None:
        return None, ["start kit: invalid project"]
    typed = [text for text in user_texts if isinstance(text, str)]
    folded = [text.casefold() for text in typed]

    def said(value: str) -> bool:
        return any(value.casefold() in text for text in folded)

    def app_named(value: Any) -> DesktopApp | None:
        name = safe_name(value)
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
            url = https(value)
            via = app_named(item.get("via")) if item.get("via") is not None else None
            if url is None or not any(url in text for text in typed):
                problems.append("start kit: link must be an https URL from your message")
            elif item.get("via") is not None and via is None:
                problems.append(f"start kit: no single installed app named in your message: {str(item['via'])[:60]}")
            else:
                host = urlsplit(url).hostname or url
                steps.append(Step("link", url, via.name if via else host, via=via.app_id if via else None))
        else:
            name = safe_name(value)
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
                wanted = safe_name(item["heading"])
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


def _step_from_json(data: Any) -> Step:
    if not isinstance(data, dict) or set(data) != {"kind", "target", "label", "heading", "via"}:
        raise ValueError("step")
    kind, target, label, heading, via = (data[k] for k in ("kind", "target", "label", "heading", "via"))
    if kind not in STEP_KINDS or not isinstance(label, str) or not label or len(label) > 2 * MAX_KIT_NAME:
        raise ValueError("step")
    ok = {
        "note": valid_relative(target) and (heading is None or (isinstance(heading, str) and heading
                                                                  and not LINK_SYNTAX.search(heading))),
        "app": isinstance(target, str) and bool(_DESKTOP_ID.match(target)) and heading is None,
        "link": https(target) is not None and heading is None,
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
        except (TypeError, ValueError):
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

"""TaskNotes tasks: what a row shows of one, and the only code that creates or changes a task note.

A change touches the named fields and leaves every other byte of the note as it was. Libraries for YAML, and TaskNotes'
own command, write the whole frontmatter anew; the command was seen to drop a comment (tried 2026-12-28).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Collection, Mapping, Sequence
from zoneinfo import ZoneInfo

from . import settings
from .files import Refused, Told, one_line, read_json
from .notes import ensure_inside

# TaskNotes' names for the fields, which are also the frontmatter names until the user maps one to another.
FIELDS = ("title", "status", "priority", "scheduled", "timeEstimate", "projects", "completedDate", "dateCreated", "dateModified")
TITLE_BAD = re.compile(r"[\\/:*?\"<>|#\[\]^\x00-\x1f]")
MAX_NOTE = 1024 * 1024
MAX_SETTINGS = 4 * 1024 * 1024


# --- What a row shows -----------------------------------------------------------------

def parse_day(value: Any) -> date | None:
    """The day of a date, or of a date with a time."""
    try:
        return date.fromisoformat(value[:10]) if isinstance(value, str) else None
    except ValueError:
        return None


def local_time(value: Any, zone: ZoneInfo) -> tuple[date, str] | None:
    """A TaskNotes date, with or without a time, as (day, "HH:MM" or "")."""
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None
    if moment is None or len(value) == 10:
        return (moment.date(), "") if moment else None
    moment = moment.astimezone(zone) if moment.tzinfo else moment
    return moment.date(), f"{moment:%H:%M}"


def short_day(day: date) -> str:
    return day.strftime("%a %d %b").upper()


def row_id(task: Mapping[str, Any]) -> str:
    return "task:" + task["path"]


def projects_of(task: Mapping[str, Any] | None) -> list[str]:
    return list(task.get("projects") or []) if task else []


def names_of(task: Mapping[str, Any] | None) -> set[str]:
    """Its projects, to compare: capitals do not matter."""
    return {p.casefold() for p in projects_of(task)}


def first_project(task: Mapping[str, Any] | None) -> str | None:
    return next(iter(projects_of(task)), None)


def projects_in_use(everything: Sequence[Mapping[str, Any]]) -> list[str]:
    return sorted({p for t in everything if t.get("archived") is not True for p in projects_of(t)}, key=str.casefold)


def estimate(task: Mapping[str, Any] | None) -> int | None:
    """Minutes; None when the user gave none."""
    return int((task or {}).get("timeEstimate") or 0) or None


def is_open(task: Mapping[str, Any]) -> bool:
    return not any(task.get(key) is True for key in ("archived", "completed", "skipped"))


def today_rows(snapshot: Mapping[str, Any], zone: ZoneInfo, day: date, current: Collection[str] = ()) -> list[dict[str, Any]]:
    """Tasks, repeating tasks and time blocks of one day, by time. `current`: rows that are planned for now."""
    rows: dict[tuple[str, str], dict[str, Any]] = {}

    def add(id: str, time: str, title: str, project: str | None, minutes: int | None, done: bool) -> None:
        status = "done" if done else "current" if id in current else "todo"
        rows.setdefault((id, time), {
            "id": id, "time": time or "—", "title": title, "project": project, "estimate": minutes, "status": status,
            "action": None if done else "start" if id.startswith("task:") else "open"})

    for task in snapshot["tasks"]:
        when = local_time(task.get("scheduled"), zone)
        if when and when[0] == day and not task.get("recurrence") and (is_open(task) or task.get("completed") is True) \
                and task.get("archived") is not True:
            add(row_id(task), when[1], task["title"], first_project(task), estimate(task), task.get("completed") is True)
    by_id = {str(task.get("id") or task["path"]): task for task in snapshot["tasks"]}
    for entry in snapshot["entries"]:
        task = by_id.get(str(entry.get("taskId")))
        when = local_time(entry.get("instanceDate") if entry.get("allDay") else entry.get("start"), zone)
        if entry.get("type") == "recurring" and not entry.get("isSkipped") and task and task.get("archived") is not True \
                and when and when[0] == day:
            add(row_id(task), when[1], task["title"], first_project(task), estimate(task), entry.get("isCompleted") is True)
    for block in snapshot["timeblocks"]:
        if block["day"] == day.isoformat():
            start, end = (local_time(f"{day}T{block.get(clock)}", zone) for clock in ("startTime", "endTime"))
            length = settings.minutes(end[1]) - settings.minutes(start[1]) if start and end else 0
            add("note:" + block["path"], start[1] if start else "", block.get("title") or block["path"], None, length if length > 0 else None, False)
    return sorted(rows.values(), key=lambda row: (row["time"], row["title"].casefold()))  # "—" comes after every digit


def loose_rows(snapshot: Mapping[str, Any], zone: ZoneInfo, day: date) -> list[dict[str, Any]]:
    """Loose ends of the days before this one, the latest first, then those without a day, the newest first."""
    carried, unscheduled = [], []
    for task in sorted(snapshot["tasks"], key=lambda t: t["title"].casefold()):
        if not is_open(task) or task.get("recurrence"):
            continue
        row = {"id": row_id(task), "title": task["title"], "project": first_project(task), "estimate": estimate(task),
               "carried_from": None, "due": (task.get("due") or "")[:10], "action": "start"}
        when = local_time(task.get("scheduled"), zone)
        if when and when[0] < day:
            carried.append((when, {**row, "carried_from": short_day(when[0])}))
        elif not task.get("scheduled"):
            unscheduled.append((task.get("dateModified") or "", row))
    return [row for part in (carried, unscheduled)
            for _, row in sorted(part, key=lambda item: item[0], reverse=True)]


def ahead_rows(snapshot: Mapping[str, Any], zone: ZoneInfo, day: date) -> list[dict[str, Any]]:
    """What waits for a day after this one, the nearest first."""
    found = []
    for task in snapshot["tasks"]:
        when = local_time(task.get("scheduled"), zone)
        if is_open(task) and not task.get("recurrence") and when and when[0] > day:
            found.append((when, task["title"].casefold(), {"id": row_id(task), "title": task["title"], "project": first_project(task), "estimate": estimate(task),
                          "when": " ".join(filter(None, (short_day(when[0]), when[1]))), "day": when[0].isoformat(), "action": "start"}))
    return [row for *_, row in sorted(found, key=lambda item: item[:2])]


def completion_days(task: Mapping[str, Any]) -> set[date]:
    """The days it was finished on: one, or for a repeating task any number."""
    return {day for value in (task.get("completedDate"), *(task.get("complete_instances") or [])) if (day := parse_day(value))}


def last_completion(everything: Sequence[Mapping[str, Any]], wanted: set[str], until: date) -> date | None:
    """When a task of these projects was last finished, repeating ones included."""
    return max((day for task in everything if wanted & names_of(task) for day in completion_days(task) if day <= until), default=None)


# --- Task notes ----------------------------------------------------------------------


def _settings(vault: Path) -> dict[str, Any]:
    return read_json(vault / ".obsidian/plugins/tasknotes/data.json", MAX_SETTINGS)


def field_names(vault: Path) -> dict[str, str]:
    """The frontmatter names TaskNotes is set to use."""
    mapping = _settings(vault).get("fieldMapping") or {}
    names = {role: mapping.get(role, role) for role in FIELDS}
    if not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z_][\w-]*", n) for n in names.values()):
        raise Told("TaskNotes uses field names I don’t understand. Nothing was changed.")
    return names


def title_in_file_name(vault: Path) -> bool:
    return _settings(vault).get("storeTitleInFilename") is not False


def tasks_folder(vault: Path) -> str:
    folder = Path(str(_settings(vault).get("tasksFolder") or "").strip() or "TaskNotes/Tasks")
    if folder.is_absolute() or ".." in folder.parts:
        raise Refused("unsafe_path", "configured tasks folder")
    return folder.as_posix()


def clean_title(value: Any) -> str:
    """A title from a model, as a file name Obsidian can link to; a long one ends with a whole word."""
    text = one_line(TITLE_BAD.sub(" ", value), 500) if isinstance(value, str) else ""
    return (text if len(text) <= 80 else text[:81].rpartition(" ")[0] or text[:80]).strip(" .")


@dataclass
class TaskProposal:
    title: str
    scheduled: str | None = None
    time_estimate: int | None = None
    project: str | None = None
    body: str = ""


def done_status(vault: Path) -> str:
    """The first status TaskNotes counts as completed."""
    statuses = _settings(vault).get("customStatuses")
    if not isinstance(statuses, list):
        return "done"
    found = [s["value"] for s in sorted((s for s in statuses if isinstance(s, dict)), key=lambda s: s.get("order") or 0)
             if s.get("isCompleted") is True and s.get("isSkipped") is not True and isinstance(s.get("value"), str)]
    if not found or not re.fullmatch(r"[\w -]+", found[0]):
        raise Told("TaskNotes has no “completed” status I understand. Nothing was changed.")
    return found[0]


def done_fields(names: Mapping[str, str], status: str, day: date | str, text: str) -> dict[str, str | None]:
    """What makes the task of this note finished, as TaskNotes would write it."""
    if not has(text, names["status"]):
        raise ValueError("the status is kept under another name")
    return {names["status"]: f'"{status}"', names["completedDate"]: f'"{day}"'}


def edit_note(text: str, changes: dict[str, str | None]) -> str:
    """Change single-line frontmatter values and nothing else. Raises ValueError when that is not certain."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise ValueError("no frontmatter")
    end = next((n for n, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), None)
    if end is None:
        raise ValueError("no frontmatter end")
    newline = "\r\n" if lines[0].endswith("\r\n") else "\n"
    for key, value in changes.items():
        found = [n for n in range(1, end) if re.match(rf"['\"]?{re.escape(key)}['\"]?\s*:", lines[n])]
        if len(found) > 1:
            raise ValueError("repeated field")
        if not found:
            if value is not None:
                lines.insert(end, f"{key}: {value}{newline}")
                end += 1
            continue
        at = found[0]
        old = lines[at].partition(":")[2].strip()
        # A comment, a block or a value that goes on below is not ours to rewrite.
        if not re.fullmatch(r"\"[^\"\\]*\"|'[^']*'|[^\"'#&*!|>{\[%@`][^#]*|", old) or \
                re.match(r"[ \t]+\S|-(\s|$)", lines[at + 1]):
            raise ValueError("unusual field")
        if value is None:
            del lines[at]
            end -= 1
        else:
            quote = "'" if old[:1] == "'" and value.startswith('"') and "'" not in value else '"'
            lines[at] = f"{key}: {value.replace(chr(34), quote)}{newline}"
    return "".join(lines)


def archive_tag(vault: Path) -> str:
    tag = str((_settings(vault).get("fieldMapping") or {}).get("archiveTag") or "archived").lstrip("#")
    if not re.fullmatch(r"[\w/-]+", tag):
        raise Told("TaskNotes uses an archive tag I don’t understand. Nothing was changed.")
    return tag


def add_to_list(text: str, key: str, item: str) -> str:
    """One more entry in a list of the frontmatter, and nothing else. Raises ValueError when that is not certain."""
    lines = text.splitlines(keepends=True)
    end = next((n for n, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), 0)
    found = [n for n in range(1, end) if re.match(rf"['\"]?{re.escape(key)}['\"]?\s*:", lines[n])]
    if not end or len(found) > 1:
        raise ValueError("no frontmatter, or the list twice")
    newline = "\r\n" if lines[0].endswith("\r\n") else "\n"
    if not found:
        lines.insert(end, f"{key}:{newline}  - {item}{newline}")
        return "".join(lines)
    at, value = found[0], lines[found[0]].partition(":")[2].strip()
    if value:
        inline = re.fullmatch(r"\[([^\[\]#]*)\]|([\w/-]+)", value)
        if not inline or re.match(r"[ \t]+\S|-(\s|$)", lines[at + 1]):
            raise ValueError("unusual list")
        present = (inline[1] if inline[2] is None else inline[2]).strip()
        lines[at] = f"{key}: [{f'{present}, ' if present else ''}{item}]{newline}"
        return "".join(lines)
    last, indent = at, "  "
    while entry := re.match(r"([ \t]*)- \S", lines[last + 1]):
        last, indent = last + 1, entry[1]
    if re.match(r"[ \t]+\S|-(\s|$)", lines[last + 1]):
        raise ValueError("unusual list")
    lines.insert(last + 1, f"{indent}- {item}{newline}")
    return "".join(lines)


def archive(text: str, names: Mapping[str, str], tag: str, stamp: str) -> str:
    """What LET GO does to a task: the same as TaskNotes' own Archive, so that it leaves the lists there too."""
    return edit_note(add_to_list(text, "tags", tag), {names["dateModified"]: f'"{stamp}"'})


def same_time(text: str, key: str, scheduled: str | None, zone: ZoneInfo) -> bool:
    """Whether the note already says this, in whatever form."""
    match = re.search(rf"(?m)^{re.escape(key)}[ \t]*:[ \t]*['\"]?([^'\"\r\n]*)", text.partition("\n---")[0])
    current = local_time(match[1].strip(), zone) if match else None
    return current == (local_time(scheduled, zone) if scheduled else None)


def has(text: str, key: str) -> bool:
    return bool(re.search(rf"(?m)^['\"]?{re.escape(key)}['\"]?\s*:", text.partition("\n---")[0]))


def render_task(vault: Path, task: TaskProposal, *, created: datetime) -> str:
    """A new task note, as this vault's TaskNotes would write one."""
    names, settings, stamp = field_names(vault), _settings(vault), created.isoformat(timespec="milliseconds")
    lines = ["---", f"{names['title']}: {json.dumps(task.title, ensure_ascii=False)}",
             f"{names['status']}: {settings.get('defaultTaskStatus') or 'open'}", f"{names['priority']}: {settings.get('defaultTaskPriority') or 'none'}"]
    if task.scheduled:
        lines.append(f"{names['scheduled']}: {json.dumps(task.scheduled)}")
    if task.time_estimate:
        lines.append(f"{names['timeEstimate']}: {task.time_estimate}")
    if task.project:
        lines += [f"{names['projects']}:", f"  - {json.dumps(task.project, ensure_ascii=False)}"]
    lines += [f"{names['dateCreated']}: {json.dumps(stamp)}", f"{names['dateModified']}: {json.dumps(stamp)}",
              "tags:", f"  - {str(settings.get('taskTag') or 'task').lstrip('#')}", "createdBy: perseverance-planning", "---", *([task.body, ""] if task.body else [""])]
    return "\n".join(lines)


def create_task(vault: Path, task: TaskProposal, *, created: datetime) -> Path:
    """Create a new task note; never overwrites an existing one."""
    path = vault / tasks_folder(vault) / f"{task.title}.md"
    ensure_inside(vault, path)
    text = render_task(vault, task, created=created)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(text)
    except FileExistsError as error:
        raise Refused("task_exists", task.title) from error
    return path


def read_note(path: Path) -> str:
    """The note byte for byte: `read_text` would turn Windows line ends into others."""
    data = path.read_bytes()
    if len(data) > MAX_NOTE:
        raise ValueError("too large")
    return data.decode("utf-8")

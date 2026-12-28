"""The conversation about goals (ADR 0020): one answer at a time, and changes the user accepts one by one.

The model names changes; code decides what each would do, shows it as before and after, and leaves out what does not fit.
`accept` writes only what was accepted, to the goals note and to task notes. Each accepted change can be taken back while
the conversation lasts: a note is then made again from what it was, with the other accepted changes. The conversation
itself is not stored.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from . import goals, tasks
from .daybook import State, ask, read_rows
from .files import Refused, Told, one_line, read_json, replace_file
from .goals import GOALS_NOTE
from .model import COUNCIL, Question
from .notes import ensure_inside, outline, resolve_note

MAX_TASKS = 120
MAX_SAID = 30  # messages sent along
MAX_WORDS = 1500
MAX_CHANGES = 6  # in one answer
MAX_TEXT = 240
MAX_DAYS = 366  # how far ahead a task may be put
BACKGROUND, REMEMBERED = "Around the goals", "To remember"

INSTRUCTIONS = COUNCIL + """
You talk with them about their goals. Help them see what they want, what is in the way and what is realistic. You see \
their goals note, their tasks and what was said. Beside the conversation they see the changes you propose, each with \
before and after, and accept or refuse each one. You never change anything yourself, so never say that something is \
changed, saved or planned.

Give three fields:
- say: your answer, one to three short sentences. Ask at most one question, and only one whose answer matters. It is \
legitimate to do less, to wait or to stop: say so plainly when it fits.
- changes: what should be different because of what they just said, usually none to two. None while you are still \
finding out what they mean. Do what they ask for, and nothing they did not ask for or agree to.
- drop: labels of waiting changes, like "P1", that no longer fit what they said. To alter a waiting change, drop it and \
propose the new one.

Each change has a kind, and uses only the fields named here; the others are empty, minutes 0:
- "add to goal": goal, text. One new line under a goal, for example how often or how much.
- "milestone": goal, text. A step they would call an achievement.
- "change line": line, text. `line` is one line of the note, copied exactly; `text` replaces it, or is empty to remove it.
- "new goal": goal (a short name), text (what they want, in their words).
- "rename goal": goal, text (the new name).
- "put goal aside": goal. It moves to the background part of the note and is no longer suggested.
- "remember": text. Something about their life that will matter later, such as days that are impossible. Only when they \
said it, and it is not in the note yet.
- "new task": text (a concrete action in a few words), project (one of the listed, or empty), day, time, minutes.
- "move task": task (its label, like "T2"), day, time, minutes. An empty day takes it off its day.
- "rename task": task, text.
- "let go task": task. It stays in their notes and leaves their lists.
- why: always. One short sentence, at most 140 characters, using only facts given to you.
`day` is YYYY-MM-DD and `time` HH:MM, or empty when they did not say one and it does not matter. `minutes` is 0 when unknown.

Write goals and lines in their own words where you can. Tasks that repeat cannot be changed here, and a task is marked \
done when they close the day; say so if they ask. Do not invent appointments, deadlines, opening hours, people or \
progress. No blame, no praise, no counting of missed days. Answer in the language they write in; keep the note in its \
own language. Plain text only, no lists or headings. Do not use tools.
"""
KINDS = ("add to goal", "milestone", "change line", "new goal", "rename goal", "put goal aside", "remember", "new task",
         "move task", "rename task", "let go task")
_TEXT = {"type": "string"}
_CHANGE = {"kind": {"type": "string", "enum": list(KINDS)}, **{name: _TEXT for name in ("goal", "line", "text", "task", "project", "day", "time")},
           "minutes": {"type": "integer"}, "why": _TEXT}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["say", "changes", "drop"], "properties": {
    "say": _TEXT, "drop": {"type": "array", "items": _TEXT}, "changes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": list(_CHANGE), "properties": _CHANGE}}}}
QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=120, nothing="No answer came back. You can send it again.",
                    instead="You can change the note yourself: OPEN THE NOTE.")


# --- What the model sees -----------------------------------------------------------


def _day_and_time(scheduled: str | None) -> str:
    """As the panel writes it: "TUE 29 DEC · 19:30"."""
    if not scheduled:
        return ""
    day, _, clock = scheduled.partition("T")
    return tasks.short_day(date.fromisoformat(day)) + (f" · {clock}" if clock else "")


def gather(vault: Path, now: datetime, home_dir: Path) -> dict[str, Any]:
    """The goals note and the open tasks, as they are now."""
    snapshot, row = read_rows(vault, now)
    note, links, let_go = goals.read_goals_note(vault)[0], goals.load_links(home_dir), tasks.load_let_go(home_dir)
    if note is not None and len(note.encode()) > goals.MAX_GOALS_BYTES:
        raise Told("Your goals note is too long to talk about. Shorten it in Obsidian.")
    found = []
    for task in snapshot["tasks"]:
        id = tasks.row_id(task)
        if tasks.is_open(task) and let_go.get(id) != (task.get("dateModified") or ""):
            when = tasks.local_time(task.get("scheduled"), now.tzinfo)
            scheduled = when[0].isoformat() + (f"T{when[1]}" if when[1] else "") if when else None
            found.append({**row(id, title=task["title"]), "scheduled": scheduled})
    found.sort(key=lambda t: (t["scheduled"] or "9", t["title"].casefold()))
    finished = {}
    for goal in goals.own_goals(note or "", links):
        last = tasks.last_completion(snapshot["tasks"], goals.goal_projects(goal.name, links), now.date())
        finished[goal.name] = (now.date() - last).days if last else None
    titles = {t["title"].casefold() for t in snapshot["tasks"]}
    return {"note": note, "tasks": found[:MAX_TASKS], "finished": finished, "links": links, "titles": titles,
            "projects": tasks.projects_in_use(snapshot["tasks"])}


def build_prompt(asked: Mapping[str, Any], known: Mapping[str, Any], now: datetime) -> str:
    lines = [f"Now: {now:%A %Y-%m-%d %H:%M}.", "", "## Their goals note", (known["note"] or "(none yet)").strip(),
             "", "## Goals and last finished task"]
    lines += [f"- {name} | " + ("nothing finished yet" if days is None else "today" if days == 0 else f"{days} days ago")
              for name, days in known["finished"].items()] or ["(none)"]
    lines += ["", "## Projects", ", ".join(known["projects"]) or "(none)", "", "## Open tasks"]
    lines += [f"- T{n} | {t['title']} | {(t['scheduled'] or 'no day').replace('T', ' ')} | project: {', '.join(t['projects']) or '-'} | "
              f"{t['dur'] or 'unknown'} min" + (f" | due {t['due']}" if t["due"] else "") + (" | repeats" if t["fixed"] else "")
              for n, t in enumerate(known["tasks"], 1)] or ["(none)"]
    for title, changes in (("Waiting for them to accept or refuse", asked.get("waiting", [])), ("They accepted", asked.get("accepted", [])),
                           ("They refused; do not propose it again", asked.get("refused", []))):
        if changes:
            lines += ["", f"## {title}"] + [f"- P{n} | {_in_words(c)}" for n, c in enumerate(changes, 1)]
    lines += ["", "## The conversation"]
    lines += [f"{'THEY' if turn.get('me') else 'YOU'}: {one_line(turn['text'], MAX_WORDS)}" for turn in asked["said"][-MAX_SAID:]]
    return "\n".join([*lines, "", "Answer their last message."])


def _in_words(change: Mapping[str, Any]) -> str:
    return " | ".join(one_line(change.get(key), MAX_TEXT) for key in ("kind", "head", "old", "new", "more") if change.get(key))


# --- What a change does to the goals note --------------------------------------------


def _line(value: Any) -> str:
    """One line of plain text for the note: no heading, list mark or task tag of its own."""
    text = re.sub(r"^(?:[\s>#*+-]+|\[[ xX]?\]\s)+", "", one_line(value, MAX_TEXT))
    return "" if re.search(r"#task\b", text, re.I) or re.search(r"[\x00-\x1f\x7f]", text) else text


def _name(value: Any) -> str:
    """A goal's name, which is also a heading Obsidian can link to."""
    return one_line(tasks.TITLE_BAD.sub(" ", value), goals.MAX_NAME) if isinstance(value, str) else ""


_ITEM = re.compile(r"\s*[-*+] ")
_MILESTONE = re.compile(r"\s*[-*+] \[[ xX]\] ")


class _Note:
    """The goals note as lines, with where each part begins."""

    def __init__(self, text: str) -> None:
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self.tail = text[len(text.rstrip()):] if text else self.newline
        self.lines, self.levels, self.names = map(list, zip(*outline(text), strict=True)) if text else ([], [], [])
        if text and self.text() != text:
            raise ValueError("mixed line ends")
        tops = [n for n, level in enumerate(self.levels) if level == 1]
        goal = next((n for n, level in enumerate(self.levels) if level == 2), None)
        if not tops or (goal is not None and goal < tops[0]):  # without a title a second `#` would not end the goals
            start = next((n for n, level in enumerate(self.levels) if level != -1), len(self.lines)) if self.levels[:1] == [-1] else 0
            self._insert(start, ["# Goals", ""], (1, "Goals"))
            tops = [start, *(n + 2 for n in tops)]
        self.end = tops[1] if len(tops) > 1 else len(self.lines)  # of the goals

    def _insert(self, at: int, lines: list[str], *headings: tuple[int, str]) -> None:
        known = iter(headings)
        marks = [next(known) if line.startswith("#") else (0, "") for line in lines]
        self.lines[at:at], self.levels[at:at], self.names[at:at] = lines, [m[0] for m in marks], [m[1] for m in marks]

    def section(self, name: str, start: int, stop: int) -> tuple[int, int]:
        at = [n for n in range(start, stop) if self.levels[n] == 2 and self.names[n].strip() == name]
        if len(at) != 1:
            raise ValueError("no such heading")
        return at[0], next((n for n in range(at[0] + 1, stop) if self.levels[n] in (1, 2)), stop)

    def _last(self, start: int, stop: int) -> int:
        """After the last written line of a part."""
        while stop > start + 1 and not self.lines[stop - 1].strip():
            stop -= 1
        return stop

    def add(self, section: tuple[int, int], text: str, mark: str = "") -> None:
        at = self._last(*section)
        item = bool(_ITEM.match(self.lines[at - 1])) and not self.levels[at - 1]
        line = f"- {mark}{text}" if mark or item else text
        self._insert(at, [line] if item or at - 1 == section[0] else ["", line])

    def own_part(self, section: tuple[int, int]) -> tuple[int, int]:
        return section[0], next((n for n in range(section[0] + 1, section[1]) if self.levels[n] > 2), section[1])

    def text(self) -> str:
        return self.newline.join(self.lines).rstrip() + self.tail


def apply_to_note(text: str | None, change: Mapping[str, Any]) -> str:
    """The note with one change. Raises ValueError when that cannot be done with certainty."""
    text = text or ""
    note, kind, before = _Note(text), change["kind"], [g.name for g in goals.parse_goals(text)]
    goal, words = _name(change.get("goal")), _line(change.get("text"))
    expected = list(before)
    if kind == "new goal":
        if not goal or goal.casefold() in {n.strip().casefold() for n in note.names if n} or len(before) >= goals.MAX_GOALS:
            raise ValueError("no new goal")
        at = note._last(0, note.end)
        note._insert(at, ["", f"## {goal}", *([words] if words else [])], (2, goal))
        expected.append(goal)
    elif kind == "remember":
        if not words:
            raise ValueError("nothing to remember")
        if note.end == len(note.lines):
            at = note._last(0, note.end)
            note._insert(at, ["", f"# {BACKGROUND}"], (1, BACKGROUND))
            note.end = at + 1
        if REMEMBERED not in note.names[note.end:]:
            at = note._last(note.end, len(note.lines))
            note._insert(at, ["", f"## {REMEMBERED}", f"- {words}"], (2, REMEMBERED))
        else:
            start, stop = note.section(REMEMBERED, note.end, len(note.lines))
            note._insert(note._last(start, stop), [f"- {words}"])
    elif kind == "change line":
        wanted = one_line(change.get("line"), goals.MAX_GOALS_BYTES)
        at = [n for n, line in enumerate(note.lines) if note.levels[n] == 0 and wanted
              and wanted in (one_line(line, len(line)), _line_of(line))]
        if len(at) != 1:
            raise ValueError("no such line")
        mark = re.match(r"\s*(?:[-*+] (?:\[[ xX]\] )?|\d+[.)] )?", note.lines[at[0]])[0]
        note.lines[at[0]:at[0] + 1] = [mark + words] if words else []
    else:
        start, stop = note.section(goal, 0, note.end)
        if kind in ("add to goal", "milestone") and not words:
            raise ValueError("nothing to add")
        if kind == "add to goal":
            note.add((start, stop), words)
        elif kind == "milestone":
            own = note.own_part((start, stop))
            steps = [n for n in range(*own) if note.levels[n] == 0 and _MILESTONE.match(note.lines[n])]
            if len(steps) >= goals.MAX_MILESTONES:
                raise ValueError("too many milestones")
            if steps:
                note._insert(steps[-1] + 1, [f"- [ ] {words}"])
            else:
                note.add(own, words, "[ ] ")
        elif kind == "rename goal":
            new = _name(change.get("text"))
            if not new or new.casefold() in {n.strip().casefold() for n in note.names if n}:
                raise ValueError("no new name")
            note.lines[start] = f"## {new}"
            expected[expected.index(goal)] = new
        elif kind == "put goal aside":
            moved = note.lines[start:stop]
            del note.lines[start:stop]
            title = [] if note.end < len(note.levels) else ["", f"# {BACKGROUND}"]
            while note.lines and not note.lines[-1].strip():
                note.lines.pop()
            note.lines += [*title, "", *moved]
            expected.remove(goal)
        else:
            raise ValueError("unknown change")
    after = note.text()
    if [g.name for g in goals.parse_goals(after)] != expected or len(after.encode()) > goals.MAX_GOALS_BYTES:
        raise ValueError("the goals would not be what was shown")
    return after


def _line_of(line: str) -> str:
    """A line of the note without its list mark, as a model may copy it."""
    return one_line(re.sub(r"^\s*(?:[-*+] (?:\[[ xX]\] )?|\d+[.)] )", "", line), len(line))


# --- What a change does to a task -----------------------------------------------------


def _linked(vault: Path, note: Path) -> bool:
    """Whether another note links to this one. Only Obsidian can rename those links along."""
    name = re.escape(note.stem)
    link = re.compile(rf"\[\[(?:[^\]|#]*/)?{name}(?:\.md)?\s*[\]|#^]|\]\(<?(?:[^)]*/)?(?:{name}|{re.escape(note.stem.replace(' ', '%20'))})\.md", re.I)
    for path in vault.rglob("*.md"):
        if path != note and not any(part.startswith(".") for part in path.relative_to(vault).parts):
            try:
                if link.search(path.read_text(encoding="utf-8", errors="replace")):
                    return True
            except OSError:
                return True
    return False


def _apply(where: str, text: str | None, change: Mapping[str, Any], names: Mapping[str, str]) -> tuple[str, str]:
    """The path and the text of a note after one accepted change."""
    kind = change["kind"]
    if where == GOALS_NOTE:
        return where, apply_to_note(text, change)
    if kind == "new task":
        if text is not None:
            raise ValueError("the task exists")
        return where, change["written"]
    if text is None:
        raise ValueError("no task")
    fields: dict[str, str | None] = {names["dateModified"]: f'"{change["stamp"]}"'}
    if kind == "rename task":
        if tasks.has(text, names["title"]):
            fields[names["title"]] = f'"{change["title"]}"'
        elif not change["by_file"]:
            raise ValueError("no title")
        where = str(Path(where).with_name(f"{change['title']}.md")) if change["by_file"] else where
    elif kind in ("move task", "let go task"):
        if change.get("dated") and not tasks.has(text, names["scheduled"]):
            raise ValueError("the day is kept under another name")
        fields[names["scheduled"]] = f'"{change["scheduled"]}"' if kind == "move task" and change["scheduled"] else None
        if kind == "move task" and change["minutes"]:
            fields[names["timeEstimate"]] = str(change["minutes"])
    else:
        raise ValueError("unknown change")
    return where, tasks.edit_note(text, fields)


# --- From the model's answer to changes on the screen ---------------------------------


def _scheduled(raw: Mapping[str, Any], now: datetime) -> str | None:
    """The day and time of a task, None for no day. Raises ValueError for one that makes no sense."""
    day, clock = raw.get("day") or "", raw.get("time") or ""
    if not day:
        return None
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", day) or (clock and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", clock)):
        raise ValueError("no day")
    if not timedelta() <= date.fromisoformat(day) - now.date() <= timedelta(days=MAX_DAYS) or (day == now.date().isoformat() and clock and clock < f"{now:%H:%M}"):
        raise ValueError("not ahead")
    return f"{day}T{clock}" if clock else day


def _shown(raw: Mapping[str, Any], known: Mapping[str, Any], now: datetime, vault: Path) -> dict[str, Any]:
    """One change as the panel shows it and `accept` takes it. Raises ValueError when it does not fit the notes."""
    kind = raw["kind"]
    change: dict[str, Any] = {"id": secrets.token_hex(4), "kind": kind, "old": "", "more": "", "why": one_line(raw.get("why"), 200)}
    minutes = raw.get("minutes") if isinstance(raw.get("minutes"), int) else 0
    if kind == "new task":
        title, scheduled = tasks.clean_title(raw.get("text")), _scheduled(raw, now)
        project = raw.get("project") if raw.get("project") in known["projects"] else None
        if not title or title.casefold() in known["titles"] or not (minutes == 0 or 5 <= minutes <= 480):
            raise ValueError("no new task")
        more = [_day_and_time(scheduled) or "no day", f"{minutes} min" if minutes else "", project or ""]
        return {**change, "head": "New task", "new": f"+ {title}", "more": " · ".join(filter(None, more)),
                "title": title, "scheduled": scheduled, "minutes": minutes, "project": project}
    if kind in ("move task", "rename task", "let go task"):
        label = re.fullmatch(r"T(\d+)", raw.get("task") or "")
        task = known["tasks"][int(label[1]) - 1] if label and 0 < int(label[1]) <= len(known["tasks"]) else None
        if task is None or task["fixed"]:
            raise ValueError("no such task")
        was = _day_and_time(task["scheduled"])
        change = {**change, "head": task["title"], "task": task["id"], "rev": task["rev"], "dated": task["dated"], "old": was or "no day"}
        if kind == "let go task":
            return {**change, "old": was or "loose end", "new": "let go"}
        if kind == "move task":
            scheduled = _scheduled(raw, now)
            minutes = minutes if 5 <= minutes <= 480 and minutes != task["dur"] else 0
            if scheduled == task["scheduled"] and not minutes:
                raise ValueError("nothing changes")
            return {**change, "new": (_day_and_time(scheduled) or "no day") + (f" · {minutes} min" if minutes else ""),
                    "scheduled": scheduled, "minutes": minutes}
        title = tasks.clean_title(raw.get("text"))
        if not title or title.casefold() in known["titles"]:
            raise ValueError("no new name")
        if tasks.title_in_file_name(vault) and _linked(vault, vault / task["id"].partition(":")[2]):
            raise ValueError("other notes link to it")
        return {**change, "old": task["title"], "new": title, "title": title}
    apply_to_note(known["note"], raw)  # only to see that it can be done
    goal, text = _name(raw.get("goal")), _line(raw.get("text"))
    if goal and kind in ("add to goal", "milestone", "rename goal", "put goal aside") and goal not in known["finished"]:
        raise ValueError("no such goal")
    head = {"new goal": "New goal", "remember": "To remember", "change line": "A line"}.get(kind, goal)
    change = {**change, "head": f"{head} · your goals note", "goal": goal, "text": text, "rev": _hash(known["note"])}
    if kind == "change line":
        return {**change, "line": one_line(raw["line"], goals.MAX_GOALS_BYTES), "old": _line_of(raw["line"]), "new": text or "removed"}
    if kind == "rename goal":
        return {**change, "text": _name(raw["text"]), "old": goal, "new": _name(raw["text"])}
    if kind == "put goal aside":
        return {**change, "old": "a goal", "new": "put aside, in the background part"}
    if kind == "new goal":
        return {**change, "new": f"+ {goal}", "more": text}
    return {**change, "new": f"+ {text}"}


def _hash(text: str | None) -> str:
    return "" if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def check(raw: Any, asked: Mapping[str, Any], known: Mapping[str, Any], now: datetime, vault: Path) -> dict[str, Any]:
    if not isinstance(raw, dict) or not one_line(raw.get("say"), 600) or not isinstance(raw.get("changes"), list):
        raise Refused("model_invalid_output")
    waiting = asked.get("waiting", [])
    drop = [waiting[int(m[1]) - 1]["id"] for label in raw.get("drop") or [] if isinstance(label, str)
            and (m := re.fullmatch(r"P(\d+)", label)) and 0 < int(m[1]) <= len(waiting)]
    seen = {(c["kind"], c["head"], c["new"]) for c in waiting if c["id"] not in drop}
    changes, missed = [], 0
    for item in raw["changes"][:MAX_CHANGES]:
        try:
            change = _shown(item, known, now, vault)
        except (ValueError, KeyError, TypeError, AttributeError):
            missed += 1
            continue
        if (key := (change["kind"], change["head"], change["new"])) not in seen:
            seen.add(key)
            changes.append(change)
    left_out = "" if not missed else "One change didn’t fit your notes, so I left it out." if missed == 1 else f"{missed} changes didn’t fit your notes, so I left them out."
    return {"ok": True, "say": one_line(raw["say"], 600), "changes": changes, "drop": drop, "left_out": left_out}


def answer(vault: Path, asked: dict[str, Any], model: Any, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    known = gather(vault, now, home_dir)
    return ask(QUESTION, build_prompt(asked, known, now), lambda raw: check(raw, asked, known, now, vault), model, state)


# --- Accepting and taking back --------------------------------------------------------


def _read(path: Path) -> str | None:
    try:
        return tasks.read_note(path)
    except FileNotFoundError:
        return None


def _put(vault: Path, was: str, where: str, text: str | None) -> None:
    """Writes a note, moves it, or takes away one that this conversation created."""
    old, new = vault / was, vault / where
    if text is None:
        old.unlink()
        return
    ensure_inside(vault, new)
    if where == was and old.exists():
        replace_file(new, text)
        return
    if new.exists():
        raise ValueError("the name is taken")
    replace_file(new, text)
    if where != was:
        old.unlink()


def _prepared(vault: Path, change: dict[str, Any], names: Mapping[str, str], now: datetime) -> tuple[str, dict[str, Any]]:
    """The note a change is about, and the change with what it needs to be done again later."""
    change = {**change, "stamp": now.isoformat(timespec="milliseconds")}
    if change["kind"] == "new task":
        title = tasks.clean_title(change["title"])
        task = tasks.TaskProposal(title, change["scheduled"], change["minutes"] or None, "none", change["project"], "")
        return f"{tasks.tasks_folder(vault)}/{title}.md", {**change, "written": tasks.render_task(vault, task, created=now)}
    if "task" not in change:
        return GOALS_NOTE, change
    note = resolve_note(vault, change["task"].partition(":")[2])
    if note is None:
        raise ValueError("gone")
    if change["kind"] == "rename task":
        change = {**change, "title": tasks.clean_title(change["title"]), "by_file": tasks.title_in_file_name(vault)}
        if change["by_file"] and _linked(vault, note):
            raise Told(f"Other notes link to “{change['head']}”. Rename it in Obsidian, which changes the links too.")
    return note.relative_to(vault.resolve()).as_posix(), change


def accept(vault: Path, asked: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """Writes what was accepted, one change after the other. What cannot be written is told and changes nothing."""
    names, done, failed = tasks.field_names(vault), [], []
    journal = read_json(state.folder / "talk.json", 64 * 1024 * 1024)
    notes = journal["notes"] if journal.get("talk") == asked["talk"] else []  # what an older conversation did stays done
    for change in asked["changes"]:
        try:
            where, op = _prepared(vault, change, names, now)
            current = _read(vault / where)
            if change["kind"] == "new task" and current is not None:
                raise Told(f"You already have a task called “{change['title']}”.")
            entry = next((n for n in notes if n["path"] == where), None)
            if entry is None or current != entry["last"]:
                if _hash(current) != change.get("rev", ""):
                    raise Told(f"“{change['head']}” changed in the meantime, so I left it alone. Say it again to see it as it is now.")
                notes = [n for n in notes if n is not entry]
                entry = {"base": where, "before": current, "path": where, "last": current, "ops": []}
                notes.append(entry)
            path, after = _apply(where, current, op, names)
            if path != where and (vault / path).exists():
                raise Told(f"You already have a task called “{change['new']}”.")
            entry.update(path=path, last=after, ops=[*entry["ops"], op])
            state.write("talk.json", {"talk": asked["talk"], "notes": notes})  # the way back comes first
            _put(vault, where, path, after)
        except Told as error:
            failed.append(str(error))
            continue
        except (Refused, ValueError):
            failed.append(f"“{change['head']}” can’t be changed safely. Change it in Obsidian.")
            continue
        _local(home_dir, op, True)
        done.append(change["id"])
    return {"ok": True, "done": done, "failed": failed}


def _local(home_dir: Path, op: Mapping[str, Any], on: bool) -> None:
    """What the panel remembers beside the notes: tasks that were let go, and the projects of a renamed goal."""
    if op["kind"] == "let go task":
        let_go = {k: v for k, v in tasks.load_let_go(home_dir).items() if k != op["task"]}
        tasks.save_let_go(home_dir, {**let_go, **({op["task"]: op["stamp"]} if on else {})})
    elif op["kind"] == "rename goal":
        goals.rename_links(home_dir, op["goal"], op["text"], on)


def take_back(vault: Path, asked: dict[str, Any], state: State, *, home_dir: Path) -> dict[str, Any]:
    """Undoes one accepted change: the note is made again from what it was, with the other changes."""
    journal = read_json(state.folder / "talk.json", 64 * 1024 * 1024)
    notes = journal.get("notes", []) if journal.get("talk") == asked["talk"] else []
    entry = next((n for n in notes if any(op["id"] == asked["id"] for op in n["ops"])), None)
    if entry is None:
        raise Told("This can’t be undone any more.")
    op = next(op for op in entry["ops"] if op["id"] == asked["id"])
    if _read(vault / entry["path"]) != entry["last"]:
        raise Told(f"“{op['head']}” changed since, so I left it alone.")
    names, rest = tasks.field_names(vault), [o for o in entry["ops"] if o is not op]
    where, text = entry["base"], entry["before"]
    try:
        for other in rest:
            where, text = _apply(where, text, other, names)
        _put(vault, entry["path"], where, text)
    except ValueError as error:
        raise Told("Another change builds on this one. Undo that one first.") from error
    entry.update(path=where, last=text, ops=rest)
    state.write("talk.json", {**journal, "notes": [n for n in notes if n["ops"]]})
    _local(home_dir, op, False)
    return {"ok": True}

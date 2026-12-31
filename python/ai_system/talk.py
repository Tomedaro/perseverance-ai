"""The conversation about goals (ADR 0020): one answer at a time, and changes the user accepts one by one.

The model names changes; code decides what each would do, shows it as before and after, and leaves out what does not fit.
`accept` writes only what was accepted, to the goals note and to task notes. Each accepted change can be taken back while
the conversation lasts: a note is then made again from what it was, with the other accepted changes. The conversation
itself is not stored.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from . import goals, lab, resume, tasks
from .change import ends, follow, to_prepare
from .daybook import State, ask, read_rows, without_labels
from .files import Refused, Told, one_line, read_json, replace_file
from .goals import DIRECTION, GOALS_NOTE
from .model import COUNCIL, Question
from .notes import ensure_inside, outline, resolve_note

MAX_TASKS = 120
MAX_SAID = 60  # messages sent along; a talk about where to go is long
MAX_WORDS = 1500
MAX_SAY = 900
MAX_CHANGES = 8  # in one answer
MAX_TEXT = 240
MAX_POINTS = 6
MAX_DAYS = 366  # how far ahead a task may be put, or back it may have been finished
BACKGROUND, REMEMBERED = "Around the goals", "To remember"
THERE = "There when: "

INSTRUCTIONS = COUNCIL + """
You talk with them about their goals and their life. You see their goals note, their tasks and what was said. Beside \
the conversation they see the changes you propose as cards, and accept or refuse each one. You never change anything \
yourself, so never say that something is changed, saved or planned: "I would mark it done", not "I marked it done".

Go exactly as deep as what they say.

When they want something small and clear, propose it at once and say so in one or two sentences.

A card is a question, and they can refuse it. So when you say in words what could be different, such as which tasks \
belong to a goal, put it on a card in the same answer. Do not ask first whether you should propose it.

When it is about direction (they do not know what they want, want to change their life or work, have a new or vague \
aspiration, or ask for help with goals and plans), understand them before you propose anything:
1. Ask one question at a time, and let each grow out of their last answer. Use what the note already says instead of \
asking for it. When they leave a question unanswered, go on from what they did say and do not ask it again. Look for what they want to be able to do and how they want to live, what drew them in before, what they \
have tried and why it stopped, what they would give up for it, and what time and strength they really have. Ask for a \
concrete moment or example when an answer is general. When they are stuck, offer two or three real possibilities to \
react to. Never run through a list of questions.
2. When you can say it back, usually after three to six answers, propose "understood" and ask what is wrong or missing \
in it. Do not propose goals in the same answer. Correct the card when they correct you.
3. When they agree or accept it, propose one "whole goal" for each direction that matters: rarely more than three. Tell \
them which one you would begin with, and why.
4. Hold it against their real life: their constraints, the time they named and the goals they already have. When \
together it is too much, say so and say which should wait. Name a contradiction once, with what they said, and offer a \
smaller version; then respect their decision.
If they would rather have a proposal now than another question, propose at once: "understood" and the goals together, so \
that what they told you is kept.

When they reached a milestone, ask or propose what the next one needs. Give tasks to the nearest milestone only; plans \
for later ones would be guesses.

Give three fields:
- say: your answer. One to three short sentences; up to five when you say something back or explain a choice. At most one \
question. Plain words, concrete, no list, no summary of the cards. It is legitimate to do less, to wait or to stop.
- changes: what should be different because of what they said. Often none. Only what their words lead to, nothing out of the blue.
- drop: labels of waiting changes, like "P1", that no longer fit. To alter a waiting change, drop it and propose it anew, \
complete.

Each change has a kind, and uses only the fields named here; the others are empty, minutes 0, lists empty:
- "understood": points, two to six short lines in the first person, in their own words where you can: where they want to \
go, what matters to them, what is in the way, what they can give. Facts and wishes they stated, no diagnosis, no praise. \
It replaces the earlier lines under "Where I am going", so repeat what still holds.
- "whole goal": goal (a short name; the exact name if it is in the note already), text (why it matters to them, one \
sentence in the first person), there_when (how they would know they are there: something one can see or do), milestones \
(three to six steps on the way in order, each something they can do or show, the first within reach in a few weeks), \
step (the first task, a concrete action of at most 30 minutes in at most eight words, or empty), day, time and minutes of that step. For a goal \
that is in the note, leave out what the note says already.
- "add to goal": goal, text. One new line under a goal, for example how often or how much.
- "milestone": goal, text. One more step they would call an achievement.
- "milestone reached": goal, line (the milestone, copied exactly). Only when they say they reached it.
- "change line": line, text. `line` is one line of the note, copied exactly; `text` replaces it, or is empty to remove it.
- "rename goal": goal, text (the new name).
- "put goal aside": goal. It moves to the background part of the note and is no longer suggested.
- "remember": text. Something about their life that will matter later, such as days that are impossible. Only when they \
said it, and it is in neither the note nor "understood".
- "tasks of goal": goal (the exact name), tasks (the labels of all tasks that belong under it, like ["T2", "T5"]). It puts \
them under the goal, so that finishing one counts for it and its next step is one of them. One card for each goal. Use it \
when they sort their tasks, agree that some belong to a goal, or ask which ones do; also when they want to see the tasks \
of a goal that has none yet, though some would fit. Leave out those that are under it already \
and those that do not serve it; a task may stay without a goal.
- "new task": text (a concrete action in at most eight words), project (the name of the goal it serves, one of the \
listed projects, or empty), day, time, minutes.
- "move task": task (its label, like "T2"), day, time, minutes. An empty day takes it off its day.
- "rename task": task, text.
- "task done": task, day (the day they finished it, or empty for today). Whenever they say that a task is done, also in \
passing. Never because they plan to do it or probably did it.
- "let go task": task. For what no longer matters to them, not for what they finished. It is archived: it \
leaves every list and its note stays. When they want a task deleted, this is what you can do.
- why: always, except for "understood" and "whole goal". One short sentence, at most 140 characters, using only facts \
given to you.
`day` is YYYY-MM-DD and `time` HH:MM, or empty when they did not say one and it does not matter. `minutes` is 0 when unknown.

Labels like "T2" and "P1" are only for the fields that ask for them. They do not see them, so in `say` and `why` call a \
task by its name.

Tasks that repeat cannot be changed here; say so if they ask. Do not invent appointments, deadlines, opening hours, people, feelings or progress. No blame, no flattery, no counting of missed \
days, no slogans. Answer in the language they write in; keep the note in its own language. Plain text only. Do not use tools.
"""
# Only when he said yes to it in the lab (lab.py, ADR 0029).
DOUBT = """They asked for this: when they are about to decide something that matters, let your one question be, once in this \
conversation, what would show them that they are wrong. Not when they sort tasks or have asked for something small, and not \
when it was asked above already."""
KINDS = ("understood", "whole goal", "add to goal", "milestone", "milestone reached", "change line", "rename goal", "put goal aside",
         "remember", "tasks of goal", "new task", "move task", "rename task", "task done", "let go task")
_TEXT = {"type": "string"}
_CHANGE = {"kind": {"type": "string", "enum": list(KINDS)}, **{name: _TEXT for name in ("goal", "line", "text", "there_when", "step", "task", "project", "day", "time")},
           **{name: {"type": "array", "items": _TEXT} for name in ("points", "milestones", "tasks")}, "minutes": {"type": "integer"}, "why": _TEXT}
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
    snapshot, row = read_rows(vault, now, home_dir)
    note, links = goals.read_goals_note(vault)[0], goals.load_links(home_dir)
    if note is not None and len(note.encode()) > goals.MAX_GOALS_BYTES:
        raise Told("Your goals note is too long to talk about. Shorten it in Obsidian.")
    found = []
    for task in snapshot["tasks"]:
        id = tasks.row_id(task)
        if tasks.is_open(task):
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
            "projects": tasks.projects_in_use(snapshot["tasks"]), "doubt": "rule" in lab.changes(home_dir)}


def build_prompt(asked: Mapping[str, Any], known: Mapping[str, Any], now: datetime) -> str:
    lines = [f"Now: {now:%A %Y-%m-%d %H:%M}.", "", "## Their goals note", (known["note"] or "(none yet)").strip(),
             "", "## Goals, the tasks under each, and when the last one was finished"]
    for name, days in known["finished"].items():
        wanted = goals.goal_projects(name, known["links"])
        under = [f"T{n}" for n, t in enumerate(known["tasks"], 1) if wanted & {p.casefold() for p in t["projects"]}]
        lines.append(f"- {name} | tasks under it: {', '.join(under) or 'none'} | "
                     + ("nothing finished yet" if days is None else "today" if days == 0 else f"{days} days ago"))
    lines += [] if known["finished"] else ["(none)"]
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
    return "\n".join([*lines, "", *([DOUBT, ""] if known["doubt"] else []), "Answer their last message."])


def _in_words(change: Mapping[str, Any]) -> str:
    said = [one_line(change.get(key), MAX_TEXT) for key in ("kind", "head", "old", "new", "more") if change.get(key)]
    return " | ".join(said + [f"{part['name'].lower() or 'lines'}: {' / '.join(part['lines'])}" for part in change.get("parts", [])])


# --- What a change does to the goals note --------------------------------------------


def _line(value: Any) -> str:
    """One line of plain text for the note: no heading, list mark or task tag of its own."""
    text = re.sub(r"^(?:[\s>#*+-]+|\[[ xX]?\]\s)+", "", one_line(value, MAX_TEXT))
    return "" if re.search(r"#task\b", text, re.I) or re.search(r"[\x00-\x1f\x7f]", text) else text


def _lines(value: Any, limit: int) -> list[str]:
    found = [_line(item)[:limit] for item in value] if isinstance(value, list) else []
    return list(dict.fromkeys(filter(None, found)))[:goals.MAX_MILESTONES]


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
            self.insert(start, ["# Goals", ""], (1, "Goals"))
            tops = [start, *(n + 2 for n in tops)]
        self.end = tops[1] if len(tops) > 1 else len(self.lines)  # of the goals

    def insert(self, at: int, lines: list[str], *headings: tuple[int, str]) -> None:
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
        self.insert(at, [line] if item or at - 1 == section[0] else ["", line])

    def fill(self, goal: str, why: str, there: str, steps: list[str]) -> None:
        """What a goal holds, beside what it holds already."""
        if why:  # after his own words
            start, stop = self.above_milestones(self.section(goal, 0, self.end))
            there_at = next((n for n in range(start, stop) if self.lines[n].startswith(THERE)), stop)
            self.insert(self._last(start, there_at), [why])
            self.end += 1
        if there:
            start, stop = self.own_part(self.section(goal, 0, self.end))
            old = next((n for n in range(start, stop) if self.lines[n].startswith(THERE)), None)
            if old is not None:
                self.lines[old] = THERE + there
            else:  # above the milestones
                at = self._last(*self.above_milestones((start, stop)))
                self.insert(at, [*([""] if at - 1 != start else []), THERE + there])
                self.end += 1 + (at - 1 != start)
        known = {_line_of(line).casefold() for line in self.lines}
        for step in steps:
            if step.casefold() in known:
                continue
            own = self.own_part(self.section(goal, 0, self.end))
            old = [n for n in range(*own) if self.levels[n] == 0 and _MILESTONE.match(self.lines[n])]
            if len(old) >= goals.MAX_MILESTONES:
                raise ValueError("too many milestones")
            size = len(self.lines)
            if old:
                self.insert(old[-1] + 1, [f"- [ ] {step}"])
            else:
                self.add(own, step, "[ ] ")
            self.end += len(self.lines) - size

    def background(self, name: str, lines: list[str], *, afresh: bool) -> None:
        """Lines below the goals, under a heading of their own. `afresh`: instead of what is there."""
        if self.end == len(self.lines):
            at = self._last(0, self.end)
            self.insert(at, ["", f"# {BACKGROUND}"], (1, BACKGROUND))
            self.end = at + 1
        lines = [f"- {line}" for line in lines]
        if name not in self.names[self.end:]:
            self.insert(self._last(self.end, len(self.lines)), ["", f"## {name}", *lines], (2, name))
            return
        start, stop = self.section(name, self.end, len(self.lines))
        last = self._last(start, stop)
        if afresh:
            for part in (self.lines, self.levels, self.names):
                del part[start + 1:last]
            last = start + 1
        self.insert(last, lines)

    def above_milestones(self, section: tuple[int, int]) -> tuple[int, int]:
        """The words of a goal; the milestones stay last."""
        start, stop = self.own_part(section)
        return start, next((n for n in range(start, stop) if self.levels[n] == 0 and _MILESTONE.match(self.lines[n])), stop)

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
    if kind == "whole goal":
        if goal not in before:
            if not goal or goal.casefold() in {n.strip().casefold() for n in note.names if n} or len(before) >= goals.MAX_GOALS:
                raise ValueError("no new goal")
            at = note._last(0, note.end)
            note.insert(at, ["", f"## {goal}"], (2, goal))
            note.end += 2
            expected.append(goal)
        note.fill(goal, words, _line(change.get("there_when")), _lines(change.get("milestones"), goals.MAX_MILESTONE_TEXT))
    elif kind in ("remember", "understood"):
        name, lines = (REMEMBERED, [words]) if kind == "remember" else (DIRECTION, _lines(change.get("points"), MAX_TEXT))
        if not lines or not lines[0]:
            raise ValueError("nothing to keep")
        note.background(name, lines, afresh=kind == "understood")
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
            note.add(note.above_milestones((start, stop)), words)
        elif kind == "milestone":
            own = note.own_part((start, stop))
            steps = [n for n in range(*own) if note.levels[n] == 0 and _MILESTONE.match(note.lines[n])]
            if len(steps) >= goals.MAX_MILESTONES:
                raise ValueError("too many milestones")
            if steps:
                note.insert(steps[-1] + 1, [f"- [ ] {words}"])
            else:
                note.add(own, words, "[ ] ")
        elif kind == "milestone reached":
            wanted = one_line(change.get("line"), MAX_TEXT)
            at = [n for n in range(start, stop) if note.levels[n] == 0 and _MILESTONE.match(note.lines[n]) and wanted == _line_of(note.lines[n])]
            if len(at) != 1 or "[ ]" not in note.lines[at[0]]:
                raise ValueError("no such milestone")
            note.lines[at[0]] = note.lines[at[0]].replace("[ ]", "[x]", 1)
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
    if kind == "let go task":
        return where, tasks.archive(text, names, change["tag"], change["stamp"])
    fields: dict[str, str | None] = {names["dateModified"]: f'"{change["stamp"]}"'}
    if kind == "add project":
        return where, tasks.edit_note(tasks.add_to_list(text, names["projects"], json.dumps(change["project"], ensure_ascii=False)), fields)
    if kind == "rename task":
        if tasks.has(text, names["title"]):
            fields[names["title"]] = f'"{change["title"]}"'
        elif not change["by_file"]:
            raise ValueError("no title")
        where = str(Path(where).with_name(f"{change['title']}.md")) if change["by_file"] else where
    elif kind == "move task":
        if change.get("dated") and not tasks.has(text, names["scheduled"]):
            raise ValueError("the day is kept under another name")
        fields[names["scheduled"]] = f'"{change["scheduled"]}"' if change["scheduled"] else None
        if change["minutes"]:
            fields[names["timeEstimate"]] = str(change["minutes"])
    elif kind == "task done":
        fields.update(tasks.done_fields(names, change["status"], change["finished"], text))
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
        project, link = _project(raw.get("project"), known)
        if not title or title.casefold() in known["titles"] or not (minutes == 0 or 5 <= minutes <= 480):
            raise ValueError("no new task")
        more = [_day_and_time(scheduled) or "no day", f"{minutes} min" if minutes else "", project or ""]
        return {**change, "head": "New task", "new": f"+ {title}", "more": " · ".join(filter(None, more)),
                "title": title, "scheduled": scheduled, "minutes": minutes, "project": project, "link": link}
    if kind in ("move task", "rename task", "task done", "let go task"):
        label = re.fullmatch(r"T(\d+)", raw.get("task") or "")
        task = known["tasks"][int(label[1]) - 1] if label and 0 < int(label[1]) <= len(known["tasks"]) else None
        if task is None or task["fixed"]:
            raise ValueError("no such task")
        was = _day_and_time(task["scheduled"])
        change = {**change, "head": task["title"], "task": task["id"], "rev": task["rev"], "dated": task["dated"], "old": was or "no day"}
        if kind == "let go task":
            return {**change, "old": was or "loose end", "new": "let go", "more": "The note stays, archived."}
        if kind == "task done":
            today = resume.closing_day(now)
            day = date.fromisoformat(raw["day"]) if raw.get("day") else today
            if not timedelta() <= today - day <= timedelta(days=MAX_DAYS):
                raise ValueError("not a day it can have been finished on")
            return {**change, "old": was or "loose end", "new": "✓ done" + (f" · {tasks.short_day(day)}" if day != today else ""), "finished": day.isoformat()}
        if kind == "move task":
            scheduled = _scheduled(raw, now)
            minutes = minutes if 5 <= minutes <= 480 and minutes != task["dur"] else 0
            if scheduled == task["scheduled"] and not minutes:
                raise ValueError("nothing changes")
            return {**change, "new": (_day_and_time(scheduled) or "no day") + (f" · {minutes} min" if minutes else ""),
                    "scheduled": scheduled, "was": task["scheduled"], "minutes": minutes, "projects": task["projects"]}
        title = tasks.clean_title(raw.get("text"))
        if not title or title.casefold() in known["titles"]:
            raise ValueError("no new name")
        if tasks.title_in_file_name(vault) and _linked(vault, vault / task["id"].partition(":")[2]):
            raise ValueError("other notes link to it")
        return {**change, "old": task["title"], "new": title, "title": title}
    if kind == "tasks of goal":
        return _tasks_of_goal(raw, known, vault, change)
    if kind == "whole goal":
        return _whole_goal(raw, known, now, change)
    if kind == "understood":
        points = _lines(raw.get("points"), MAX_TEXT)[:MAX_POINTS]
        change = {**change, "head": "What I understood · your goals note", "new": "", "why": "", "points": points, "rev": _hash(known["note"]),
                  "old": " ".join(goals.background_lines(known["note"] or "", DIRECTION)), "parts": [{"name": "", "lines": points}]}
        apply_to_note(known["note"], change)
        return change
    apply_to_note(known["note"], raw)  # only to see that it can be done
    goal, text = _name(raw.get("goal")), _line(raw.get("text"))
    if goal and kind in ("add to goal", "milestone", "milestone reached", "rename goal", "put goal aside") and goal not in known["finished"]:
        raise ValueError("no such goal")
    head = {"remember": "To remember", "change line": "A line"}.get(kind, goal)
    change = {**change, "head": f"{head} · your goals note", "goal": goal, "text": text, "rev": _hash(known["note"])}
    if kind == "change line":
        return {**change, "line": one_line(raw["line"], goals.MAX_GOALS_BYTES), "old": _line_of(raw["line"]), "new": text or "removed"}
    if kind == "rename goal":
        return {**change, "text": _name(raw["text"]), "old": goal, "new": _name(raw["text"])}
    if kind == "put goal aside":
        return {**change, "old": "a goal", "new": "put aside, in the background part"}
    if kind == "milestone reached":
        return {**change, "line": one_line(raw["line"], MAX_TEXT), "new": f"✓ {one_line(raw['line'], MAX_TEXT)}"}
    return {**change, "new": f"+ {text}"}


def _project(name: Any, known: Mapping[str, Any]) -> tuple[str | None, str]:
    """The project of a task, from a goal or a project; and the goal, when its project has to be remembered first."""
    if name in known["finished"]:
        return goals.own_project(name, known["links"], known["projects"]), name if known["links"].get(name) == [] else ""
    return (name if name in known["projects"] else None), ""


def _tasks_of_goal(raw: Mapping[str, Any], known: Mapping[str, Any], vault: Path, change: dict[str, Any]) -> dict[str, Any]:
    """Several tasks put under one goal: one card, one change in each task note."""
    goal, names = _name(raw.get("goal")), tasks.field_names(vault)
    if goal not in known["finished"]:
        raise ValueError("no such goal")
    (project, link), wanted, each, left = _project(goal, known), goals.goal_projects(goal, known["links"]), [], []
    for label in dict.fromkeys(raw.get("tasks") or []):
        place = re.fullmatch(r"T(\d+)", label)
        task = known["tasks"][int(place[1]) - 1] if place and 0 < int(place[1]) <= len(known["tasks"]) else None
        if task is None or wanted & {p.casefold() for p in task["projects"]}:
            continue
        one = {"id": change["id"], "kind": "add project", "head": task["title"], "task": task["id"], "rev": task["rev"], "project": project, "link": link}
        try:
            if task["fixed"]:
                raise ValueError("it repeats")
            _apply(task["id"], tasks.read_note(vault / task["id"].partition(":")[2]), {**one, "stamp": ""}, names)
        except ValueError:
            left.append(task["title"])
        else:
            each.append(one)
    if not each:
        raise ValueError("no tasks")
    return {**change, "head": f"{goal} · its tasks", "new": "", "goal": goal, "each": each, "parts": [{"name": "GO UNDER THIS GOAL", "lines": [one["head"] for one in each]}],
            "more": f"I can’t change these, so they stay as they are: {', '.join(left)}." if left else ""}


def _whole_goal(raw: Mapping[str, Any], known: Mapping[str, Any], now: datetime, change: dict[str, Any]) -> dict[str, Any]:
    """A goal with all it needs on one card: why, how he would know, milestones, and the first task."""
    goal, why, there = _name(raw.get("goal")), _line(raw.get("text")), _line(raw.get("there_when"))
    if known["links"].get(goal, []) is None:
        raise ValueError("he said this is no goal")
    present = {line.casefold() for line in (_line_of(line) for line in (known["note"] or "").splitlines()) if line}
    why = "" if why.casefold() in present else why
    steps = [step for step in _lines(raw.get("milestones"), goals.MAX_MILESTONE_TEXT) if step.casefold() not in present]
    if not (why or there or steps):
        raise ValueError("nothing new")
    change = {**change, "head": f"{goal} · {'your goals note' if goal in known['finished'] else 'a new goal'}", "new": "", "why": "", "goal": goal,
              "text": why, "there_when": there, "milestones": steps, "rev": _hash(known["note"]), "step": None}
    old = next((line for line in (known["note"] or "").splitlines() if line.startswith(THERE)), "") if goal in known["finished"] else ""
    if there and old and old in goals.goal_text(known["note"], [goal]).splitlines():
        change["old"] = old
    apply_to_note(known["note"], change)
    parts = [("WHY", [why]), ("THERE WHEN", [there]), ("MILESTONES", steps)]
    if raw.get("step"):  # a step that does not fit does not cost him the goal
        try:
            step = _shown({**raw, "kind": "new task", "text": raw["step"], "project": goal, "why": ""}, {**known, "finished": {**known["finished"], goal: None}}, now, Path())
        except ValueError:
            pass
        else:
            change["step"] = {**step, "id": change["id"]}
            when = " · ".join(filter(None, [_day_and_time(step["scheduled"]), f"{step['minutes']} min" if step["minutes"] else ""]))
            parts.append(("FIRST STEP", [step["title"], *([when] if when else [])]))
    return {**change, "parts": [{"name": name, "lines": lines} for name, lines in parts if lines and lines[0]]}


def _hash(text: str | None) -> str:
    return "" if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def check(raw: Any, asked: Mapping[str, Any], known: Mapping[str, Any], now: datetime, vault: Path) -> dict[str, Any]:
    if not isinstance(raw, dict) or not one_line(raw.get("say"), MAX_SAY) or not isinstance(raw.get("changes"), list):
        raise Refused("model_invalid_output")
    waiting = asked.get("waiting", [])
    drop = [waiting[int(m[1]) - 1]["id"] for label in raw.get("drop") or [] if isinstance(label, str)
            and (m := re.fullmatch(r"P(\d+)", label)) and 0 < int(m[1]) <= len(waiting)]
    called = {f"T{n}": t["title"] for n, t in enumerate(known["tasks"], 1)} | {f"P{n}": c["head"] for n, c in enumerate(waiting, 1)}
    changes, missed = [], 0
    for item in raw["changes"][:MAX_CHANGES]:
        try:
            change = _shown(item, known, now, vault)
        except (ValueError, KeyError, TypeError, AttributeError):
            missed += 1
            continue
        change["why"] = without_labels(change["why"], called)
        if any(_same(change, other) for other in changes):
            continue
        # A card that is worked on stays where it is. There is only one for what he understood, and for each whole goal
        # and the tasks of each goal.
        old = next((c for c in waiting if c["kind"] == change["kind"] and (c["id"] in drop or change["kind"] in ("understood", "whole goal", "tasks of goal"))
                    and (change["kind"] not in ("whole goal", "tasks of goal") or c["head"].casefold() == change["head"].casefold())), None)
        if old is None and any(_same(change, c) for c in waiting):
            continue
        changes.append({**change, "instead": old["id"] if old else ""})
    left_out = "" if not missed else "One change didn’t fit your notes, so I left it out." if missed == 1 else f"{missed} changes didn’t fit your notes, so I left them out."
    return {"ok": True, "say": one_line(without_labels(raw["say"], called), MAX_SAY), "changes": changes, "drop": drop, "left_out": left_out}


def _same(one: Mapping[str, Any], other: Mapping[str, Any]) -> bool:
    return _in_words(one) == _in_words(other)


def answer(vault: Path, asked: dict[str, Any], model: Any, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    known = gather(vault, now, home_dir)
    return ask(QUESTION, build_prompt(asked, known, now), lambda raw: check(raw, asked, known, now, vault), model, state, asked["who"])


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
        task = tasks.TaskProposal(title, change["scheduled"], change["minutes"] or None, change["project"])
        return f"{tasks.tasks_folder(vault)}/{title}.md", {**change, "written": tasks.render_task(vault, task, created=now)}
    if "task" not in change:
        return GOALS_NOTE, change
    note = resolve_note(vault, change["task"].partition(":")[2])
    if note is None:
        raise ValueError("gone")
    if change["kind"] == "task done":
        change = {**change, "status": tasks.done_status(vault)}
    if change["kind"] == "let go task":
        change = {**change, "tag": tasks.archive_tag(vault)}
    if change["kind"] == "rename task":
        change = {**change, "title": tasks.clean_title(change["title"]), "by_file": tasks.title_in_file_name(vault)}
        if change["by_file"] and _linked(vault, note):
            raise Told(f"Other notes link to “{change['head']}”. Rename it in Obsidian, which changes the links too.")
    return note.relative_to(vault.resolve()).as_posix(), change


def _planned(vault: Path, change: dict[str, Any], notes: list[dict[str, Any]], names: Mapping[str, str], now: datetime) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """The journal's entry of a note as this change leaves it, where the note is now, and what was done. Writes nothing."""
    where, op = _prepared(vault, change, names, now)
    current = _read(vault / where)
    if change["kind"] == "new task" and current is not None:
        raise Told(f"You already have a task called “{change['title']}”.")
    entry = next((n for n in notes if n["path"] == where), None)
    if entry is None or current != entry["last"]:
        if _hash(current) != change.get("rev", ""):
            raise Told(f"“{change['head']}” changed in the meantime, so I left it alone. Say it again to see it as it is now.")
        entry = {"base": where, "before": current, "ops": []}
    path, after = _apply(where, current, op, names)
    if path != where and (vault / path).exists():
        raise Told(f"You already have a task called “{change['new']}”.")
    return {**entry, "path": path, "last": after, "ops": [*entry["ops"], op]}, where, op


def _effect(op: Mapping[str, Any]) -> dict[str, Any]:
    """What `change.follow` needs to know. It counts what really changes: a card about the length carries the day as well."""
    if op["kind"] in ("new task", "move task"):
        day = (op.get("scheduled") or "")[:10]
        return {"day": None if day == (op.get("was") or "")[:10] else day}
    return {"over": op["kind"] in ("task done", "let go task")}


def _with_way_back(entry: dict[str, Any], op: dict[str, Any], home_dir: Path, now: datetime) -> dict[str, Any]:
    """The started task and its line, as they were before the first card that ends or moves the task. For all such cards
    together: while one of them still stands, the task stays ended."""
    effect = _effect(op)
    ended = ends(effect.get("over", False), effect.get("day"), now) if op["kind"] != "new task" else None
    if ended is None:
        return entry
    way, first = resume.way_back(home_dir, "task:" + entry["path"], now, ended), entry.get("way")
    if first and any(o.get("ends") for o in entry["ops"][:-1]) and way["place"] == first["left"] and not way["on"]:
        way = {**first, "left": way["left"]}
    return {**entry, "way": way, "ops": [*entry["ops"][:-1], {**op, "ends": True}]}


def accept(vault: Path, asked: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """Writes what was accepted, one card after the other. What cannot be written is told and changes nothing. `prepare`:
    the tasks that should have something to say."""
    names, done, failed, prepare = tasks.field_names(vault), [], [], []
    journal = read_json(state.folder / "talk.json", 64 * 1024 * 1024)
    notes = journal["notes"] if journal.get("talk") == asked["talk"] else []  # what an older conversation did stays done
    for change in asked["changes"]:
        try:  # a whole goal can bring its first task, and a goal gets several tasks at once: all or nothing
            planned = [_planned(vault, part, notes, names, now) for part in change.get("each") or (change, change.get("step")) if part]
            planned = [(_with_way_back(entry, op, home_dir, now), where, op) for entry, where, op in planned]
            notes = [n for n in notes if n["path"] not in {where for _, where, _ in planned}] + [entry for entry, _, _ in planned]
            state.write("talk.json", {"talk": asked["talk"], "notes": notes})  # the way back comes first
            for entry, where, op in planned:
                _put(vault, where, entry["path"], entry["last"])
                _local(home_dir, op, True)
                row_id, effect = "task:" + entry["path"], _effect(op)
                if where != entry["path"]:
                    resume.rename(home_dir, "task:" + where, row_id, now)
                follow(home_dir, row_id, now, **effect)
                prepare += to_prepare(home_dir, row_id, op.get("projects") or [op.get("project") or ""], effect.get("day"), now)
        except Told as error:
            failed.append(str(error))
        except (Refused, ValueError):
            failed.append(f"“{change['head']}” can’t be changed safely. Change it in Obsidian.")
        else:
            done.append(change["id"])
    return {"ok": True, "done": done, "failed": failed, "prepare": list(dict.fromkeys(prepare))}


def _local(home_dir: Path, op: Mapping[str, Any], on: bool) -> None:
    """What the panel remembers beside the notes: the projects of a renamed goal, and the first one of a goal that had none."""
    if op["kind"] == "rename goal":
        goals.rename_links(home_dir, op["goal"], op["text"], on)
    if on and op.get("link"):  # after UNDO it may stay: another accepted task can need it
        goals.save_link(home_dir, op["link"], [op["project"]])


def take_back(vault: Path, asked: dict[str, Any], state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """Undoes one accepted card: each of its notes is made again from what it was, with the other changes."""
    journal = read_json(state.folder / "talk.json", 64 * 1024 * 1024)
    notes = journal.get("notes", []) if journal.get("talk") == asked["talk"] else []
    names, again = tasks.field_names(vault), []
    for entry in notes:
        op = next((op for op in entry["ops"] if op["id"] == asked["id"]), None)
        if op is None:
            continue
        if _read(vault / entry["path"]) != entry["last"]:
            raise Told(f"“{op['head']}” changed since, so I left it alone.")
        where, text, rest = entry["base"], entry["before"], [o for o in entry["ops"] if o is not op]
        try:
            for other in rest:
                where, text = _apply(where, text, other, names)
        except ValueError as error:
            raise Told("Another change builds on this one. Undo that one first.") from error
        if where != entry["path"] and (vault / where).exists():
            raise Told(f"There is another “{Path(where).stem}” now, so I left it alone.")
        again.append((entry, op, {**entry, "path": where, "last": text, "ops": rest}))
    if not again:
        raise Told("This can’t be undone any more.")
    for entry, op, new in again:
        _put(vault, entry["path"], new["path"], new["last"])
        _local(home_dir, op, False)
        if new["path"] != entry["path"]:
            resume.rename(home_dir, "task:" + entry["path"], "task:" + new["path"], now)
        if op.get("ends") and not any(other.get("ends") for other in new["ops"]):
            resume.restore(home_dir, "task:" + new["path"], entry.get("way"), now)
        notes = [new if n is entry else n for n in notes]
    state.write("talk.json", {**journal, "notes": [n for n in notes if n["ops"]]})
    return {"ok": True}

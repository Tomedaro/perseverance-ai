"""The goals note, and which projects belong to a goal.

`## Name` headings are goals until a second `#` heading; what follows that one is background. The choice of projects is
private to the panel: `goal-links.json` holds the heading and the projects, or null when the user said it is no goal.
"""
from __future__ import annotations

import hashlib
import itertools
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

from .files import one_line, read_json, write_state
from .notes import outline

GOALS_NOTE = "Perseverance/Goals.md"
MAX_GOALS_BYTES = 32 * 1024
MAX_GOALS = 6
MAX_MILESTONES = 8
MAX_NAME = 80
MAX_MILESTONE_TEXT = 120
_MILESTONE = re.compile(r" {0,3}[-*+][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
MAX_GOAL = 1500
MAX_WORDS = 280  # of a goal's own text, on the panel
DIRECTION = "Where I am going"  # below the goals: what he accepted as understood in the conversation
QUIET_DAYS = 21  # without a finished task, before home asks once whether the goal is still right


def _text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value and len(value) <= limit and not _CONTROL.search(value) else None


# --- The note ----------------------------------------------------------------------


def read_goals_note(vault: Path) -> tuple[str | None, str]:
    path = vault / GOALS_NOTE
    if not path.is_file():
        return None, ""
    data = path.read_bytes()[:MAX_GOALS_BYTES + 1]
    return data.decode("utf-8", "replace"), hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Goal:
    name: str
    milestones: tuple[tuple[str, bool], ...]


def _sections(text: str) -> Iterator[tuple[str, list[tuple[str, int]]]]:
    """The `##` headings that are goals, each with the lines below it and their heading levels."""
    name, lines, titled = None, [], False
    for line, level, heading in outline(text):
        if level in (1, 2):
            if name is not None:
                yield name, lines
            name, lines = heading if level == 2 else None, []
            if level == 1 and titled:
                return
            titled = titled or level == 1
        else:
            lines.append((line, level))
    if name is not None:
        yield name, lines


def parse_goals(text: str) -> list[Goal]:
    """Milestones are the checkbox lines right under a goal, above any smaller heading."""
    goals = []
    for heading, lines in _sections(text):
        if name := _text(heading, MAX_NAME):
            own = itertools.takewhile(lambda line: line[1] <= 0, lines)
            items = [item for line, level in own if level == 0 and (item := _MILESTONE.fullmatch(line))]
            milestones = [(words, item[1] != " ") for item in items if (words := _text(item[2], MAX_MILESTONE_TEXT))]
            goals.append(Goal(name, tuple(milestones[:MAX_MILESTONES])))
    return goals[:MAX_GOALS]


def own_words(note: str, goal: str) -> str:
    """What he wrote right under a goal, without its milestones, for the panel."""
    own = (itertools.takewhile(lambda line: line[1] <= 0, lines) for name, lines in _sections(note) if name == goal)
    words = " ".join(line.strip() for line, level in next(own, ()) if level == 0 and not _MILESTONE.fullmatch(line))
    return one_line(words, MAX_WORDS + 1) if len(words) <= MAX_WORDS else one_line(words, MAX_WORDS).rpartition(" ")[0] + "…"


def goal_text(note: str, goals: Sequence[str]) -> str:
    """What the user wrote under these goals, for a model; nothing else of the note."""
    return "\n".join(line for name, lines in _sections(note) if name in goals for line, _ in lines).strip()[:MAX_GOAL]


def background_lines(note: str, name: str) -> list[str]:
    """What stands under one heading of the background, without list marks."""
    found, tops, inside = [], 0, False
    for line, level, heading in outline(note):
        tops += level == 1
        if level in (1, 2):
            inside = level == 2 and tops > 1 and heading == name
        elif inside and level == 0 and line.strip():
            found.append(re.sub(r"^\s*[-*+] ", "", line).strip())
    return found


def own_goals(text: str, links: Mapping[str, list[str] | None]) -> list[Goal]:
    """The goals of the note, without the headings the user said are not goals."""
    return [goal for goal in parse_goals(text) if links.get(goal.name, []) is not None]


# --- Which projects a goal has ------------------------------------------------------


def load_links(state_dir: Path) -> dict[str, list[str] | None]:
    """Goal heading -> the projects the user chose; None means the user said it is not a goal."""
    return {name: value for name, value in read_json(state_dir / "goal-links.json").items()
            if value is None or (isinstance(value, list) and all(isinstance(p, str) for p in value))}


def save_link(state_dir: Path, goal: str, projects: list[str] | None) -> None:
    write_state(state_dir / "goal-links.json", {**load_links(state_dir), goal: projects})


def shown_projects(name: str, links: Mapping[str, list[str] | None], in_use: list[str]) -> list[str]:
    """The same as names to show and to change, also those without an open task: what is not shown would be lost
    with the next change."""
    spelled = {p.casefold(): p for p in in_use}
    if links.get(name) is None:
        return [spelled[name.casefold()]] if name.casefold() in spelled else []
    return sorted({spelled.get(p.casefold(), p) for p in links[name]}, key=str.casefold)


def goal_projects(name: str, links: Mapping[str, list[str] | None]) -> set[str]:
    """The projects whose tasks count for a goal: the chosen ones, else the one with its name."""
    return {p.casefold() for p in links.get(name, [name]) or ()}


def own_project(name: str, links: Mapping[str, list[str] | None], in_use: Sequence[str]) -> str:
    """The project that puts a task under this goal: of its projects the one with its name, else the first; without any,
    its name."""
    chosen = links.get(name) or [name]
    project = next((p for p in chosen if p.casefold() == name.casefold()), chosen[0])
    return next((p for p in in_use if p.casefold() == project.casefold()), project)


def rename_links(state_dir: Path, old: str, new: str, on: bool) -> None:
    """A renamed goal keeps its projects. `on` false: the name went back, and the old entry was never taken away."""
    links = load_links(state_dir)
    links.pop(new, None)
    write_state(state_dir / "goal-links.json", {**links, new: links.get(old, [old])} if on else links)


def recency(last: date | None, day: date) -> tuple[str, int | None, str]:
    if last is None:
        return "none", None, "no completions yet"
    days = (day - last).days
    if days <= 1:
        return ("warm", 1, "warm · yesterday") if days else ("lit", 0, "lit · today")
    level = "cooling" if days <= 4 else "dim" if days <= 8 else "cold"
    return level, days, f"{level} · {days} days"


# --- One line on home ----------------------------------------------------------------


def _asked(state_dir: Path) -> dict[str, dict[str, Any]]:
    """Goal -> `since`: the day home first showed it or the user last answered; `reached`: the milestones he answered for."""
    return {name: value for name, value in read_json(state_dir / "goal-asked.json").items()
            if isinstance(value, dict) and isinstance(value.get("since"), str) and isinstance(value.get("reached"), list)}


def _reached(goal: Goal) -> list[str]:
    return [words for words, done in goal.milestones if done]


def answered(state_dir: Path, goal: Goal, today: date) -> None:
    """The user answered, or spoke about it. It is quiet for three weeks, or until the next milestone."""
    write_state(state_dir / "goal-asked.json", {**_asked(state_dir), goal.name: {"since": f"{today}", "reached": _reached(goal)}})


def moved_by(vault: Path, state_dir: Path, projects: set[str]) -> list[str]:
    """The goals that something finished for these projects counts for."""
    links = load_links(state_dir)
    return [goal.name for goal in own_goals(read_goals_note(vault)[0] or "", links) if projects & goal_projects(goal.name, links)]


def attention(state_dir: Path, found: Sequence[Goal], days: Mapping[str, int | None], today: date) -> tuple[str, str, str] | None:
    """(goal, "reached", milestone) or (goal, "quiet", ""): the one goal home asks about, if any.

    A milestone that was just reached comes first. A goal is quiet without a finished task for three weeks; `days` is None
    when there never was one, and the weeks then count from when home first showed the goal, which is noted here."""
    asked = _asked(state_dir)
    for goal in found:
        if goal.name not in asked or not set(asked[goal.name]["reached"]) <= set(_reached(goal)):  # new, or taken back
            since = asked.get(goal.name, {}).get("since", f"{today}")
            asked[goal.name] = {"since": since, "reached": [m for m in _reached(goal) if goal.name not in asked or m in asked[goal.name]["reached"]]}
            write_state(state_dir / "goal-asked.json", asked)
    for goal in found:
        if new := [m for m in _reached(goal) if m not in asked[goal.name]["reached"]]:
            return goal.name, "reached", new[-1]
    return next(((goal.name, "quiet", "") for goal in found
                 if (today - date.fromisoformat(asked[goal.name]["since"])).days >= QUIET_DAYS
                 and (days.get(goal.name) is None or days[goal.name] >= QUIET_DAYS)), None)

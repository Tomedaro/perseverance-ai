"""Looking back (docs/features/past.md): which goals moved on which day, and what else a day held. No model, nothing written.

The trend is light, by the rule the goals glow with on home. There are no totals: a day without anything finished is told as
that, not as a day that failed.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterable, Mapping, Sequence

from . import goals, tasks

# How far one can step back, nearest first: a name, and how many days are in sight.
SPANS = (("A WEEK", 7), ("A MONTH", 30), ("A YEAR", 365))
MAX_TEXT = 160
LEVELS = ("cold", "dim", "cooling", "warm", "lit")  # goals.recency, from dark to bright


def _glow(finished: set[date], days: Sequence[date]) -> list[int]:
    """For each day how brightly it glowed: 0 (dark) to 4 (something was finished on it)."""
    last, levels = max((day for day in finished if day < days[0]), default=None), []
    for day in days:
        last = day if day in finished else last
        level = goals.recency(last, day)[0]
        levels.append(LEVELS.index(level) if level in LEVELS else 0)
    return levels


def look_back(snapshot: Mapping[str, Any], note: str, links: Mapping[str, list[str] | None], marked: Mapping[str, Iterable[str]],
              caught: Iterable[tuple[date, str]], today: date, direction: str) -> dict[str, Any]:
    """`marked`: the days that were "kept" and "closed". `caught`: thoughts, by day. `direction`: the heading below which
    the user has written where he is going."""
    days = [today - timedelta(days=back) for back in range(SPANS[-1][1] - 1, -1, -1)]
    found = goals.own_goals(note, links)
    wanted = {goal.name: goals.goal_projects(goal.name, links) for goal in found}
    finished: dict[str, set[date]] = {name: set() for name in wanted}
    others: set[date] = set()
    held: dict[str, dict[str, Any]] = {}

    def on(day: date) -> dict[str, Any]:
        return held.setdefault(day.isoformat(), {"done": [], "caught": [], "kept": False, "closed": False})

    for task in snapshot["tasks"]:
        mine = [name for name, projects in wanted.items() if projects & tasks.names_of(task)]
        for day in sorted(tasks.completion_days(task)):
            if day > today:
                continue
            for name in mine:
                finished[name].add(day)
            if not mine:
                others.add(day)
            if day >= days[0]:
                on(day)["done"].append({"title": task["title"], "goals": mine})
    for day, text in caught:
        if days[0] <= day <= today:
            on(day)["caught"].append(tasks.one_line(text, MAX_TEXT))
    for what in ("kept", "closed"):
        for day in map(tasks.parse_day, marked[what]):
            if day and days[0] <= day <= today:
                on(day)[what] = True
    lanes = [{"name": goal.name, "goal": True, "glow": _glow(finished[goal.name], days),
              "ahead": next((words for words, done in goal.milestones if not done), "")} for goal in found]
    if others:
        lanes.append({"name": "Everything else", "goal": False, "glow": _glow(others, days), "ahead": ""})
    return {"spans": [{"name": name, "days": length} for name, length in SPANS], "today": today.isoformat(),
            "direction": goals.background_lines(note, direction), "lanes": lanes, "days": held}

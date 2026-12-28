"""The pause before a site the user named (ADR 0021): what is planned for now, and counts of what he chose.

The panel sees that the site came to the front; this module says whether anything is planned, and the panel is silent when
nothing is. Kept in the panel's private state, `home/pause.json`: numbers for each day and site, and whether it helped.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

from . import resume, today
from .files import read_json, write_state
from .kits import Kit, kit_for, urlsplit

CHOICES = ("started", "intentional", "waited", "left", "off")  # `left`: he went away from the site by himself
ANSWERS = ("yes", "no", "skipped")
MAX_DAYS = 400
QUESTION_DAYS = 7  # at most one question in so many days


def _read(state_dir: Path) -> dict[str, Any]:
    data = read_json(state_dir / "pause.json")
    days, answers = data.get("days"), data.get("answers")
    return {"days": days if isinstance(days, dict) else {}, "answers": answers if isinstance(answers, dict) else {}, "off": data.get("off")}


def _opens(kit: Kit | None, site: str) -> bool:
    return any(step.kind == "link" and site.casefold() in (urlsplit(step.target).hostname or "") for step in kit.steps) if kit else False


def planned(snapshot: Mapping[str, Any], now: datetime, known: Mapping[str, Kit], state_dir: Path, site: str,
            session: str | None = None) -> dict[str, Any]:
    """`now`: what is planned for now, to be offered instead of the site; nothing when a planned task opens the site
    itself. `next`: seconds until something else begins, 0 when nothing does. `session`: of the desktop, where a started
    task can be gone back to."""
    if not snapshot["complete"] or _read(state_dir)["off"] == resume.closing_day(now).isoformat():
        return {"now": [], "next": 0}
    left, rows, own = resume.load(state_dir, now), {}, False
    things = today.timed(snapshot, now.tzinfo)[0]
    for thing in things:
        id = ("task:" if thing.task else "note:") + thing.path
        if not thing.start <= now < thing.end or id in left["finished"]:
            continue
        kit = kit_for(thing.task, known)
        own = own or _opens(kit, site)
        on = left["on"] and left["on"]["id"] == id and left["on"]["workspace"] and left["on"]["session"] == session
        rows.setdefault(id, {"id": id, "title": thing.label, "opens": kit.opens if kit else "", "until": f"{thing.end:%H:%M}",
                             "seconds": int((thing.end - now).total_seconds()), "verb": "back" if on else "start" if thing.task else "open"})
    ahead = min((thing.start for thing in things if thing.start > now), default=now)
    return {"now": [] if own else list(rows.values()), "next": int((ahead - now).total_seconds())}


def count(state_dir: Path, site: str, choice: str, now: datetime) -> None:
    data, day = _read(state_dir), resume.closing_day(now).isoformat()
    of_day = data["days"].get(day) or {}
    of_site = of_day.get(site) or {}
    days = {**data["days"], day: {**of_day, site: {**of_site, choice: of_site.get(choice, 0) + 1}}}
    write_state(state_dir / "pause.json", {**data, "days": dict(sorted(days.items())[-MAX_DAYS:]), **({"off": day} if choice == "off" else {})})


def question(state_dir: Path, day: date) -> int:
    """How often it came up in the last days, when it is time to ask whether it helped; else 0."""
    data = _read(state_dir)
    if any((day - date.fromisoformat(asked)).days < QUESTION_DAYS for asked in data["answers"]):
        return 0
    recent = [sites for each, sites in data["days"].items() if 0 <= (day - date.fromisoformat(each)).days < QUESTION_DAYS]
    return sum(number for sites in recent for choices in sites.values() for number in choices.values())


def answer(state_dir: Path, day: date, said: str) -> None:
    data = _read(state_dir)
    write_state(state_dir / "pause.json", {**data, "answers": {**data["answers"], day.isoformat(): said}})

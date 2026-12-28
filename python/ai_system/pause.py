"""The pause before a site the user named (ADR 0021): what is planned for now, and counts of what he chose.

The panel sees that the site came to the front; this module says whether anything is planned, and the panel is silent when
nothing is. Kept in the panel's private state, `home/pause.json`: numbers for each day and site, and whether it helped.

The phone cannot ask, so it gets the plan of these days as a file in the synced vault, and leaves its own counts beside it.
Each file has one writing device: `day.json` this computer, `pause.json` the phone.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from . import resume, settings, tasks, today
from .files import read_json, replace_file, write_state
from .kits import Kit, kit_for, urlsplit

CHOICES = ("started", "intentional", "waited", "left", "off")  # `left`: he went away from the site by himself
ANSWERS = ("yes", "no", "skipped")
MAX_DAYS = 400
QUESTION_DAYS = 7  # at most one question in so many days
PHONE = "Perseverance/Phone"
PLACES = {"PipePipe": "YouTube", "AsuraScans": "AsuraScans"}  # where the phone pauses, and the site each stands for


def _read(state_dir: Path) -> dict[str, Any]:
    data = read_json(state_dir / "pause.json")
    days, answers = data.get("days"), data.get("answers")
    return {"days": days if isinstance(days, dict) else {}, "answers": answers if isinstance(answers, dict) else {}, "off": data.get("off")}


def _opens(kit: Kit | None, site: str) -> bool:
    return any(step.kind == "link" and site.casefold() in (urlsplit(step.target).hostname or "") for step in kit.steps) if kit else False


def _things(snapshot: Mapping[str, Any], now: datetime, left: Mapping[str, Any]) -> list[tuple[str, today.Timed]]:
    """Everything with a start and an end that he has not called finished, by row ID. START makes a task one for now as
    well, for its length: he said so himself. Pressed shortly before its time, both are one."""
    found = [(("task:" if thing.task else "note:") + thing.path, thing) for thing in today.timed(snapshot, now.tzinfo)[0]]
    on = left["on"]
    task = on and next((t for t in snapshot["tasks"] if tasks.row_id(t) == on["id"] and tasks.is_open(t)), None)
    if task:
        start = datetime.fromtimestamp(on["at"], now.tzinfo)
        end = start + timedelta(minutes=tasks.estimate(task) or settings.UNKNOWN_LENGTH)
        own = [thing for id, thing in found if id == on["id"] and thing.start <= end and start < thing.end]
        if not any(thing.start <= start for thing in own):
            found = [(id, thing) for id, thing in found if thing not in own]
            found.append((on["id"], replace(own[0], start=start) if own else today.Timed(start, end, task["title"], task["path"], task)))
    return sorted((pair for pair in found if pair[0] not in left["finished"]), key=lambda pair: pair[1].start)


def planned(snapshot: Mapping[str, Any], now: datetime, known: Mapping[str, Kit], state_dir: Path, site: str,
            session: str | None = None) -> dict[str, Any]:
    """`now`: what is planned for now, to be offered instead of the site; nothing when a planned task opens the site
    itself. `next`: seconds until something else begins, 0 when nothing does. `session`: of the desktop, where a started
    task can be gone back to."""
    if not snapshot["complete"] or _read(state_dir)["off"] == resume.closing_day(now).isoformat():
        return {"now": [], "next": 0}
    left, rows, own = resume.load(state_dir, now), {}, False
    things = _things(snapshot, now, left)
    for id, thing in things:
        if not thing.start <= now < thing.end:
            continue
        kit = kit_for(thing.task, known)
        own = own or _opens(kit, site)
        on = left["on"] and left["on"]["id"] == id and left["on"]["workspace"] and left["on"]["session"] == session
        rows.setdefault(id, {"id": id, "title": thing.label, "opens": kit.opens if kit else "", "until": f"{thing.end:%H:%M}",
                             "seconds": int((thing.end - now).total_seconds()), "verb": "back" if on else "start" if thing.task else "open"})
    ahead = min((thing.start for _, thing in things if thing.start > now), default=now)
    return {"now": [] if own else list(rows.values()), "next": int((ahead - now).total_seconds())}


def count(state_dir: Path, site: str, choice: str, now: datetime) -> None:
    data, day = _read(state_dir), resume.closing_day(now).isoformat()
    of_day = data["days"].get(day) or {}
    of_site = of_day.get(site) or {}
    days = {**data["days"], day: {**of_day, site: {**of_site, choice: of_site.get(choice, 0) + 1}}}
    write_state(state_dir / "pause.json", {**data, "days": dict(sorted(days.items())[-MAX_DAYS:]), **({"off": day} if choice == "off" else {})})


def _phone_app(title: str, task: Mapping[str, Any] | None, kit: Kit | None) -> tuple[str, str]:
    """The application of the phone for a task, as name and package: one that START opens, else one the task or its
    project is named after."""
    opened = [step.label for step in kit.steps if step.kind == "app"] if kit else []
    words = " ".join([title, *(tasks.projects_of(task) if task else [])])
    for name, package in settings.PHONE_APPS.items():
        if name in opened:
            return name, package
    return next(((name, package) for name, package in settings.PHONE_APPS.items() if re.search(rf"\b{re.escape(name)}\b", words, re.I)), ("", ""))


def tell_phone(vault: Path, snapshot: Mapping[str, Any], now: datetime, known: Mapping[str, Kit], state_dir: Path) -> bool:
    """Writes what has a time from now on, if that changed. After an incomplete read the phone keeps what it has."""
    if not snapshot["complete"]:
        return False
    things = []
    for id, thing in _things(snapshot, now, resume.load(state_dir, now)):
        if thing.end <= now:
            continue
        kit = kit_for(thing.task, known)
        name, package = _phone_app(thing.label, thing.task, kit)
        things.append({"id": id, "title": thing.label, "start": int(thing.start.timestamp() * 1000), "end": int(thing.end.timestamp() * 1000),
                       "until": f"{thing.end:%H:%M}", "opens": name, "app": package, "own": [place for place, site in PLACES.items() if _opens(kit, site)]})
    path, text = vault / PHONE / "day.json", json.dumps({"version": 1, "night": settings.NIGHT, "things": things}, ensure_ascii=False)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    replace_file(path, text)
    return True


def question(state_dir: Path, day: date, vault: Path) -> int:
    """How often it came up in the last days, here and on the phone, when it is time to ask whether it helped; else 0."""
    data = _read(state_dir)
    if any((day - date.fromisoformat(asked)).days < QUESTION_DAYS for asked in data["answers"]):
        return 0
    phone = read_json(vault / PHONE / "pause.json").get("days")
    days = [*data["days"].items(), *(phone.items() if isinstance(phone, dict) else ())]
    recent = [sites for each, sites in days if 0 <= (day - date.fromisoformat(each)).days < QUESTION_DAYS]
    return sum(number for sites in recent for choices in sites.values() for number in choices.values())


def answer(state_dir: Path, day: date, said: str) -> None:
    data = _read(state_dir)
    write_state(state_dir / "pause.json", {**data, "answers": {**data["answers"], day.isoformat(): said}})

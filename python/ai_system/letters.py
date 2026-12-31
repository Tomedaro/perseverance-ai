"""Letters to himself (docs/features/letters.md): what he expects, how sure he is, and the day on which it is asked about.

Kept in the panel's private state, `home/letters.json`, and nowhere else: no model gets a letter, and none is logged. Until its
day the view does not hold its words either. A letter is only his guess; how it turned out is what he said, once.

    letters   [{id, text, sure, made, day, end, ended}]: `sure` is a place in SURE, `end` is "" until he said "yes" or "no";
              `between` is there when he wrote what could come between (lab.py)
    undo      the last change: the letter's ID, and the letter as it was before (null = it was not there)
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping

from .files import Told, locked, one_line, read_json, write_state

# How sure: the word, how he is reminded of it, and how often out of a hundred it stands for. The number is never shown.
SURE = (("a coin toss", "You called it a coin toss.", 50), ("rather", "You said “rather”.", 70),
        ("quite sure", "You were quite sure.", 90), ("certain", "You were certain.", 99))
ENDS = {"yes": "It happened.", "no": "It didn’t happen."}
ENOUGH, ENOUGH_OF_ONE = 20, 5  # opened letters before anything is said about them, and about one word
EARLY_DAYS = 7
MAX_DAYS = 3 * 366
MAX_TEXT = 200
MAX_FILE = 4 * 1024 * 1024
SHOWN = 4  # opened letters of one word
GONE = "That letter is no longer there."


def spoken(day: date) -> str:
    return f"{day.day} {day:%B}"


def _month_later(day: date) -> date:
    first = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return min(first + timedelta(days=day.day - 1), last)


def _read(state_dir: Path) -> dict[str, Any]:
    path = state_dir / "letters.json"
    data = read_json(path, MAX_FILE)
    if isinstance(data.get("letters"), list):
        return data
    if path.exists():  # never written over: they are months of his
        raise Told("Your letters can’t be read. Nothing was changed.")
    return {"letters": [], "undo": None}


def _change(state_dir: Path, id: str, change: Callable[[dict[str, Any] | None], dict[str, Any] | None]) -> dict[str, Any] | None:
    """One letter as `change` makes it, null to take it away; what it was before is kept for UNDO."""
    with locked(state_dir / "letters.lock"):
        data = _read(state_dir)
        before = next((letter for letter in data["letters"] if letter["id"] == id), None)
        after = change(before)
        rest = [letter for letter in data["letters"] if letter["id"] != id]
        write_state(state_dir / "letters.json", {"letters": rest + ([after] if after else []), "undo": {"id": id, "before": before}})
        return after


def view(state_dir: Path, today: date) -> dict[str, Any]:
    """`due`: those to be opened, the oldest first. `sealed`: the others, without their words."""
    try:
        waiting, problem = sorted((x for x in _read(state_dir)["letters"] if not x["end"]), key=lambda x: (x["day"], x["made"], x["id"])), ""
    except Told as error:
        waiting, problem = [], str(error)
    now = today.isoformat()
    return {"sure": [word for word, _, _ in SURE], "problem": problem,
            "days": [["TOMORROW", (today + timedelta(days=1)).isoformat()], ["IN A WEEK", (today + timedelta(days=7)).isoformat()],
                     ["IN A MONTH", _month_later(today).isoformat()]],
            "due": [{"id": x["id"], "text": x["text"], "made": x["made"], "size": x["sure"], "sure": SURE[x["sure"]][1], "between": x.get("between", "")}
                    for x in waiting if x["day"] <= now],
            "sealed": [{"id": x["id"], "day": x["day"], "size": x["sure"]} for x in waiting if x["day"] > now]}


def seal(state_dir: Path, asked: Mapping[str, Any], today: date) -> dict[str, Any]:
    text, sure = one_line(asked.get("text"), MAX_TEXT), asked.get("sure")
    if not text:
        raise Told("Write what you expect first.")
    if type(sure) is not int or not 0 <= sure < len(SURE):
        raise Told("How sure are you? Choose a seal.")
    try:
        day = date.fromisoformat(str(asked.get("day")))
    except ValueError as error:
        raise Told("Choose the day to open it.") from error
    if not 0 < (day - today).days <= MAX_DAYS:
        raise Told("Choose a day after today, within three years.")
    letter = {"id": uuid.uuid4().hex, "text": text, "sure": sure, "made": today.isoformat(), "day": day.isoformat(), "end": "", "ended": ""}
    if between := one_line(asked.get("between"), MAX_TEXT):
        letter["between"] = between
    _change(state_dir, letter["id"], lambda _: letter)
    return {"said": f"Sealed until {spoken(day)}.", "size": sure}


def turn(state_dir: Path, id: str, end: str, today: date) -> str:
    """How it turned out, on its day or later: "yes", "no", "early" (asked again in a week) or "never" (gone, and counted nowhere)."""
    later = today + timedelta(days=EARLY_DAYS)

    def ended(letter: dict[str, Any] | None) -> dict[str, Any] | None:
        if letter is None or letter["end"] or letter["day"] > today.isoformat():
            raise Told(GONE)
        if end == "never":
            return None
        return {**letter, "day": later.isoformat()} if end == "early" else {**letter, "end": end, "ended": today.isoformat()}

    after = _change(state_dir, id, ended)
    if end in ENDS and after:
        return f"{ENDS[end]} {SURE[after['sure']][1]}"
    return f"It asks again on {spoken(later)}." if end == "early" else "Gone. It counts for nothing."


def undo(state_dir: Path) -> dict[str, Any]:
    """The last change taken back. `letter`: one that had just been sealed, so that he can go on writing it."""
    with locked(state_dir / "letters.lock"):
        data = _read(state_dir)
        last = data.get("undo")
        if not last:
            raise Told("There is nothing to take back.")
        gone = next((x for x in data["letters"] if x["id"] == last["id"]), None)
        rest = [x for x in data["letters"] if x["id"] != last["id"]]
        write_state(state_dir / "letters.json", {"letters": rest + ([last["before"]] if last["before"] else []), "undo": None})
    fresh = None if last["before"] or not gone else {key: gone[key] for key in ("text", "sure", "day", "between") if key in gone}
    return {"said": "Taken back.", "letter": fresh}


def came_true(state_dir: Path, sure: int, since: str) -> tuple[int, int]:
    """Of the letters with this seal, written since that day and opened: how many came true, and how many there are."""
    try:
        ends = [x["end"] for x in _read(state_dir)["letters"] if x["end"] and x["sure"] == sure and x["made"] >= since]
    except Told:
        return 0, 0
    return ends.count("yes"), len(ends)


def turned_out(state_dir: Path) -> dict[str, Any]:
    """The opened letters, by how sure he was, and one sentence for each word once there are enough. No total and no score."""
    opened = sorted((x for x in _read(state_dir)["letters"] if x["end"]), key=lambda x: (x["ended"], x["made"]), reverse=True)
    piles = []
    for place, (word, _, _) in enumerate(SURE):
        mine = [x for x in opened if x["sure"] == place]
        yes = sum(x["end"] == "yes" for x in mine)
        said, near = "Too few to say anything yet.", ""
        if len(opened) >= ENOUGH and len(mine) >= ENOUGH_OF_ONE:
            said = f"When you {'were' if place > 1 else 'said'} “{word}”, {yes} of {len(mine)} came true."
            closest = min(SURE, key=lambda each: abs(each[2] - 100 * yes / len(mine)))[0]
            near = "That is about what the word means." if closest == word else f"That is closer to “{closest}”."
        piles.append({"word": word, "ends": [x["end"] == "yes" for x in mine[:8]], "said": said, "near": near,
                      "letters": [{"text": x["text"], "yes": x["end"] == "yes", "day": x["ended"]} for x in mine[:SHOWN]]})
    return {"piles": piles, "first": max(range(len(SURE)), key=lambda place: (sum(x["sure"] == place for x in opened), place))}

"""The lab (docs/features/lab.md): questions about himself that he answers by trying, one at a time.

Before each he says what he expects; then he does it, and both stand side by side. Each result can change one thing where he
works anyway, once he said yes. Kept in the panel's private state, `home/lab.json`, and nowhere else; no model gets it. What he
did is stored as he did it, and what is said about it is worked out here each time.

    done     by experiment: the day, and what he did
    on       by experiment: what he answered to the change
    planted  the words of `week`: how many he expects to know, and the day on which they ask back; null = none
    backs    by caught thought: how well he could say its answer back
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from . import letters, prepare
from .files import Told, locked, one_line, read_json, write_state

ORDER = ("rule", "sure", "week", "bike")
ASKS = {"rule": ("How do you test an idea you like?", "3 minutes"),
        "sure": ("When you are 90% sure, are you right?", "4 minutes"),
        "week": ("How much of it is left in a week?", "3 minutes, and 2 in a week"),
        "bike": ("Do you know how a bicycle works?", "2 minutes")}
SHOWN = (2, 4, 6)
CHECKS = ((8, 10, 12), (1, 2, 3), (5, 10, 100), (6, 4, 2), (7, 7, 7))  # by his rule, would these follow it?
QUESTIONS = (("The Eiffel Tower today, with its antenna", "metres high", 330), ("The year Mozart was born", "", 1756),
             ("Lake Baikal, at its deepest", "metres", 1642), ("Countries in the United Nations", "", 193),
             ("The Moon, on average", "km away", 384400), ("Bones in a grown-up", "", 206),
             ("Marie Curie’s first Nobel Prize", "the year", 1903), ("The telephone, Bell’s patent", "the year", 1876))
LANGUAGE = "French"
WORDS = (("un délai", "a time limit"), ("joindre quelqu’un", "to reach someone, by phone"), ("un justificatif", "a supporting document"),
         ("en revanche", "on the other hand"), ("un préavis", "notice, before leaving"), ("relancer", "to remind someone, to follow up"),
         ("faire le point", "to take stock"), ("un acompte", "a deposit, part payment"))
PARTS = ("The frame ends before the front wheel, so that it can steer.", "The pedals sit between the wheels, low on the frame.",
         "The chain runs from the pedals to the back wheel only.")
RIPE = 7                 # days until the words ask back
COME_BACK = (1, 3, 7)    # days after his yes on which a word that went missing is asked for again
BACKS = ("had", "partly", "not")
MAX_TRIES, MAX_BACKS = 200, 1000
ENOUGH_BACKS, ENOUGH_LETTERS = 10, 5  # before anything is said about whether a change helps
AGAIN = "That can’t be used. Try it once more."
_NUMBERS = "no one two three four five six seven eight nine ten".split()


def spoken_number(n: int) -> str:
    return _NUMBERS[n] if n < len(_NUMBERS) else str(n)


def follows(numbers: Sequence[float]) -> bool:
    """The rule he looks for: any three numbers that go up."""
    return numbers[0] < numbers[1] < numbers[2]


def _plain(words: str) -> str:
    """French as he may type it: accents, the article and the kind of apostrophe do not count."""
    bare = "".join(c for c in unicodedata.normalize("NFD", words.casefold()) if not unicodedata.combining(c))
    bare = " ".join(re.sub(r"[^a-z ]", " ", bare).split())
    return re.sub(r" (?:quelqu un|qqn)$", "", re.sub(r"^(?:un|une|le|la|les|l) ", "", bare))


# --- The file ------------------------------------------------------------------------


def _read(state_dir: Path) -> dict[str, Any]:
    path = state_dir / "lab.json"
    data = read_json(path)
    if all(isinstance(data.get(part), dict) for part in ("done", "on", "backs")):
        return data
    if path.exists():  # never written over
        raise Told("What you found in the lab can’t be read. Nothing was changed.")
    return {"done": {}, "on": {}, "planted": None, "backs": {}}


def _change(state_dir: Path, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    with locked(state_dir / "lab.lock"):
        data = _read(state_dir)
        change(data)
        write_state(state_dir / "lab.json", data)
        return data


def changes(state_dir: Path) -> list[str]:
    """The experiments whose change he said yes to. Unreadable means none: his letters and conversations go on without it."""
    try:
        data = _read(state_dir)
    except Told:
        return []
    return [id for id in ORDER if data["on"].get(id) is True and id in data["done"]]


# --- What came out -------------------------------------------------------------------


def _missed(did: Mapping[str, Any]) -> list[str]:
    return [say for (say, _), typed in zip(WORDS, did["answers"]) if _plain(typed) != _plain(say)]


def _held(did: Mapping[str, Any]) -> list[bool]:
    return [low <= truth <= high for (low, high), (_, _, truth) in zip(did["ranges"], QUESTIONS)]


def _rule(did: Mapping[str, Any]) -> dict[str, Any]:
    found, tries = all(says == follows(t) for says, t in zip(did["says"], CHECKS)), len(did["tries"])
    against = sum(not t["expected"] for t in did["tries"])
    if against:
        why = f"{spoken_number(against).capitalize()} of your {spoken_number(tries)} tries {'was one' if against == 1 else 'were ones'} you expected to fail. " \
              "Those are the ones that can show you that you are wrong."
    else:
        why = ("Your one try was one" if tries == 1 else "Both tries were ones" if tries == 2 else f"All {spoken_number(tries)} tries were ones") + \
              " you expected to follow it. Each “yes” only told you that you were not wrong yet."
    return {"expected": "Found at once" if did["expected"] else "Not at once", "was": "Found" if found else "Another rule",
            "most": "6 of 29", "source": "found it at the first go (Wason 1960); later studies: about one in five",
            "said": ("You have it: " if found else "The rule was: ") + "any three numbers that go up.", "why": why,
            "note": "Looking for what fits is often sensible. It fails when the truth is wider than your idea, and from inside you can’t tell.",
            "line": f"{against} of {tries} tests could have shown you wrong." if against else "You tested an idea only with what fitted it."}


def _sure(did: Mapping[str, Any]) -> dict[str, Any]:
    held = _held(did)
    hits = sum(held)
    return {"expected": f"{did['expected']} of 8", "was": f"{hits} of 8", "most": "30 to 60 of 100", "source": "of such ranges held in many studies (Moore)",
            "said": "Your 90% is about 90%. That is rare." if hits >= 7 else "A little too sure, less than most." if hits >= 5 else "When you are sure, leave more room.",
            "why": "You gave yourself enough room, or you knew more than you thought." if hits >= 7 else "To be right 7 times of 8, your ranges would have had to be wider.",
            "note": "Eight questions are few: another eight could give one or two more or fewer.",
            "line": f"Of eight ranges you were 90% sure of, {spoken_number(hits)} held.",
            "ranges": [{"ask": ask, "low": low, "high": high, "truth": truth, "held": ok} for (ask, _, truth), (low, high), ok in zip(QUESTIONS, did["ranges"], held)]}


def _week(did: Mapping[str, Any]) -> dict[str, Any]:
    missed, expected = _missed(did), did["expected"]
    kept = len(WORDS) - len(missed)
    return {"expected": f"{expected} of 8", "was": f"{kept} of 8", "most": "over 50%, then under 20%", "source": "expected and recalled after a week, with pairs of words (Koriat 2004)",
            "said": "As many as you expected." if kept == expected else "More than you expected." if kept > expected else "Fewer than you expected.",
            "why": "Reading feels like knowing, because the answer is in front of you. Recalling is what makes it stay.",
            "note": "You may have known some of them before, and you may have met one during the week.",
            "line": f"After {did['days']} days {spoken_number(kept)} of eight words were left; you had expected {spoken_number(expected)}.", "missed": missed}


def _bike(did: Mapping[str, Any]) -> dict[str, Any]:
    wrong, before, after = did["judged"].count(False), did["expected"], did["after"]
    return {"expected": f"{before} of 7", "was": f"{after} of 7", "most": "44 of 100", "source": "who don’t cycle much drew at least one part so that it could not work (Lawson 2006)",
            "said": "It would roll. You do know how it works." if not wrong else "One part would not work." if wrong == 1 else f"{spoken_number(wrong).capitalize()} parts would not work.",
            "why": "You feel you know less than two minutes ago. You know the same; now you have seen it." if after < before
            else "Your feeling did not move." if after == before else "You feel surer than before, and you have tested it.",
            "note": "It is not about bicycles. The feeling of understanding comes from having seen a thing often, not from being able to explain it.",
            "line": f"How well you understand a bicycle: {before} of 7 before you had to draw it, {after} after." + ("" if wrong else " And it would have rolled.")}


SAYS = {"rule": _rule, "sure": _sure, "week": _week, "bike": _bike}


def _offer(id: str, data: Mapping[str, Any], state_dir: Path) -> dict[str, Any] | None:
    """What the result can change: its name, the place he meets it, what happens there, his answer, and what became of it."""
    did, helps = data["done"][id], ""
    if id == "rule":
        title, where, what = "BEFORE A DECISION", "TALK", "When you talk about a decision, the Council asks once: what would show you that you are wrong?"
    elif id == "sure":
        title, where, what = "BEFORE YOU SEAL “CERTAIN”", "LETTERS", "Before you seal a letter with the largest seal, it asks once: what could come between? You may leave it empty."
        yes, opened = letters.came_true(state_dir, 3, did["day"])
        helps = f"Of {opened} letters you were certain of since then, {yes} came true." if opened >= ENOUGH_LETTERS else "Once five letters you were certain of are open, it stands here how many came true."
    elif id == "week":
        missed = _missed(did)
        if not missed:
            return None
        title, where = "WORDS THAT WENT MISSING COME BACK", "SOMETHING TO SAY"
        what = "What you did not recall comes back in your speaking exercises: the next day, after three days and after a week. For that these words go to ChatGPT with the exercise."
        state = prepare.load(state_dir)
        if state["allowed"].get(LANGUAGE) is not True:
            what += " It begins once something is prepared for a French task; NOW asks you about that."
        met = sum(len(state["again"].get(LANGUAGE, {}).get(word, COME_BACK)) < len(COME_BACK) for word in missed)
        helps = f"{met} of {len(missed)} came back in something you said."
    else:
        title, where, what = "SAY IT BACK", "CAUGHT", "Under an answer stands SAY IT BACK: the answer goes away, and you say it in your own words. What you can’t say is what you did not understand yet."
        said = list(data["backs"].values())
        helps = f"Of {len(said)} answers you could say {said.count('had')} back." if len(said) >= ENOUGH_BACKS else "After ten answers it stands here how many you could say back."
    return {"title": title, "where": where, "what": what, "on": data["on"].get(id), "helps": helps}


def _found(id: str, data: Mapping[str, Any], state_dir: Path) -> dict[str, Any]:
    did = data["done"][id]
    return {"id": id, "ask": ASKS[id][0], "day": did["day"], "ranges": [], "missed": [], **SAYS[id](did), "change": _offer(id, data, state_dir)}


def view(state_dir: Path, today: date) -> dict[str, Any]:
    """`bench`: the glasses. Of those he has not come to yet, not even the question is told. `test`: the words ask back today."""
    try:
        data, problem = _read(state_dir), ""
    except Told as error:
        return {"problem": str(error), "bench": [], "found": [], "on": [], "test": False}
    planted = data["planted"]
    test, following, bench = bool(planted) and planted["day"] <= today.isoformat(), False, []
    for id in ORDER:
        ask, length = ASKS[id]
        state = "done" if id in data["done"] else "planted" if id == "week" and planted else "later" if following else "ready"
        following = following or state == "ready"
        side = {"done": lambda: SAYS[id](data["done"][id])["was"], "planted": lambda: "asks back now" if test else f"asks back on {letters.spoken(date.fromisoformat(planted['day']))}",
                "ready": lambda: length, "later": lambda: ""}[state]()
        bench.append({"id": id, "state": state, "ask": "" if state == "later" else ask, "side": side})
    return {"problem": problem, "bench": bench, "found": [_found(id, data, state_dir) for id in ORDER if id in data["done"]], "on": changes(state_dir), "test": test}


# --- Doing one ------------------------------------------------------------------------


def begin(state_dir: Path, id: str, today: date) -> dict[str, Any]:
    """What he needs to do it. The answers stay here."""
    data = _read(state_dir)
    if id in data["done"]:
        raise Told("You have done this one.")
    if id == "rule":
        return {"shown": SHOWN, "checks": CHECKS}
    if id == "sure":
        return {"questions": [{"ask": ask, "unit": unit} for ask, unit, _ in QUESTIONS]}
    if id == "bike":
        return {"parts": PARTS}
    planted = data["planted"]
    if not planted:
        return {"test": False, "words": [{"say": say, "hint": hint} for say, hint in WORDS], "day": letters.spoken(today + timedelta(days=RIPE))}
    if planted["day"] > today.isoformat():
        raise Told(f"They ask back on {letters.spoken(date.fromisoformat(planted['day']))}.")
    return {"test": True, "words": [{"say": "", "hint": hint} for _, hint in WORDS], "day": ""}


def _number(value: Any) -> float:
    try:
        number = float(str(value).strip().replace(",", ".").replace("−", "-"))
    except ValueError as error:
        raise Told("Three numbers, please.") from error
    if not abs(number) < 1e12:  # neither endless nor "nan"
        raise Told("Three numbers, please.")
    return number


def attempt(asked: Mapping[str, Any]) -> dict[str, Any]:
    """Three numbers of his: do they follow the rule?"""
    given = asked.get("numbers")
    if not isinstance(given, list) or len(given) != 3:
        raise Told("Three numbers, please.")
    numbers = [_number(value) for value in given]
    return {"numbers": numbers, "shown": "   ".join(f"{n:.12g}" for n in numbers), "follows": follows(numbers)}


def _place(value: Any, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise Told(AGAIN)
    return value


def _answers(value: Any, count: int, kind: type) -> list[Any]:
    if not isinstance(value, list) or len(value) != count or any(type(one) is not kind for one in value):
        raise Told(AGAIN)
    return value


def plant(state_dir: Path, asked: Mapping[str, Any], today: date) -> str:
    expected, day = _place(asked.get("expected"), 0, len(WORDS)), today + timedelta(days=RIPE)

    def change(data: dict[str, Any]) -> None:
        if data["planted"] or "week" in data["done"]:
            raise Told("They are planted already.")
        data["planted"] = {"expected": expected, "made": today.isoformat(), "day": day.isoformat()}

    _change(state_dir, change)
    return f"Sealed until {letters.spoken(day)}."


def finish(state_dir: Path, id: str, asked: Mapping[str, Any], today: date) -> dict[str, Any]:
    """What he did, checked and kept; and what came out."""
    def change(data: dict[str, Any]) -> None:
        if id in data["done"]:
            raise Told("You have done this one.")
        did: dict[str, Any] = {"day": today.isoformat()}
        if id == "rule":
            tries = asked.get("tries")
            if type(asked.get("expected")) is not bool or not isinstance(tries, list) or not 0 < len(tries) <= MAX_TRIES or any(not isinstance(t, dict) for t in tries):
                raise Told(AGAIN)
            did |= {"expected": asked["expected"], "rule": one_line(asked.get("rule"), 200), "says": _answers(asked.get("says"), len(CHECKS), bool),
                    "tries": [{"numbers": attempt(t)["numbers"], "expected": t.get("expected") is True} for t in tries]}
        elif id == "sure":
            ranges = [_answers(one, 2, int) for one in _answers(asked.get("ranges"), len(QUESTIONS), list)]
            if any(low > high for low, high in ranges):
                raise Told("The first number is the lower one.")
            did |= {"expected": _place(asked.get("expected"), 0, 8), "ranges": ranges}
        elif id == "week":
            planted = data["planted"]
            if not planted or planted["day"] > today.isoformat():
                raise Told("It is not their day yet.")
            did |= {"expected": planted["expected"], "days": (today - date.fromisoformat(planted["made"])).days,
                    "answers": [one_line(one, 80) for one in _answers(asked.get("answers"), len(WORDS), str)]}
            data["planted"] = None
        else:
            did |= {"expected": _place(asked.get("expected"), 1, 7), "after": _place(asked.get("after"), 1, 7), "judged": _answers(asked.get("judged"), len(PARTS), bool)}
        data["done"][id] = did

    return _found(id, _change(state_dir, change), state_dir)


# --- What follows ----------------------------------------------------------------------


def switch(state_dir: Path, id: str, yes: bool, today: date) -> str:
    def change(data: dict[str, Any]) -> None:
        if id not in data["done"] or (id == "week" and not _missed(data["done"][id])):
            raise Told("This result changes nothing.")
        data["on"][id] = yes

    data = _change(state_dir, change)
    if id == "week":
        days = [(today + timedelta(days=n)).isoformat() for n in COME_BACK]
        prepare.bring_back(state_dir, LANGUAGE, {word: days for word in _missed(data["done"][id])} if yes else {})
    return "Switched on. It stands under WHAT IT CHANGED." if yes else "Then it stays a result."


def forget(state_dir: Path, id: str) -> str:
    """The result goes, and with it what followed from it. For words that are still planted: they are taken out."""
    def change(data: dict[str, Any]) -> None:
        planted = id == "week" and data["planted"]
        if id not in data["done"] and not planted:
            raise Told("It is gone already.")
        data["done"].pop(id, None)
        data["on"].pop(id, None)
        if id == "week":
            data["planted"] = None
        if id == "bike":
            data["backs"] = {}

    _change(state_dir, change)
    if id == "week":
        prepare.bring_back(state_dir, LANGUAGE, {})
    return "Gone, and with it what followed from it."


def said_back(state_dir: Path, thought: str, how: str) -> None:
    """How well he could say an answer in his own words. The words themselves are not kept."""
    def change(data: dict[str, Any]) -> None:
        data["backs"].pop(thought, None)
        data["backs"] = dict([*data["backs"].items(), (one_line(thought, 80), how)][-MAX_BACKS:])

    _change(state_dir, change)

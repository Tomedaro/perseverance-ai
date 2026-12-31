"""Something to say, prepared for a speaking task before the user begins (change 0027, ADR 0019).

For a project that is a language, once the user said yes: a question to answer aloud, words to guess, a way to begin, and an
example that is shown afterwards. `day.prepare_task` makes the call. Everything is one private file in the panel's state:

    allowed   by language: what the user answered
    asking    by task: the request whose answer is still wanted; a NO or a newer request ends it
    ready     by task: what is ready, until it was used; it belongs to that task as it was, not to whatever lies at its path
    missing   by language: words the user said he was missing, until he used a set that had them
    again     by language: words he did not recall in the lab (lab.py), each with the days on which it is wanted again
    asked     by language: the last questions, so that they are not repeated
    refused   by language: how often in a row a set was put away
    phone     by language: a few more, to say away from the laptop (phone.py, ADR 0027); each names its task
"""
from __future__ import annotations

import contextlib
import hashlib
import re
import unicodedata
import uuid
from datetime import date
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

from . import tasks
from .files import Refused, locked, one_line, read_json, write_state
from .model import Question

LANGUAGES = {name: language for language, names in {
    "French": "french français francais французский", "English": "english anglais английский", "German": "german deutsch немецкий",
    "Spanish": "spanish español испанский", "Italian": "italian italiano итальянский", "Chinese": "chinese mandarin 中文 китайский",
    "Russian": "russian русский", "Japanese": "japanese 日本語 японский", "Portuguese": "portuguese português португальский",
}.items() for name in names.split()}
MAX_TASKS, MAX_MISSING, MAX_ASKED = 30, 12, 6
FOR_PHONE = 3  # for each language
LATE_DAYS = 14  # a word no exercise had until then is let go
WORDS = (3, 6)  # how many are accepted; five are asked for
LONGEST = {"question": 220, "begin": 120, "example": 700}  # beyond what is asked for, it is not shown
MAX_WORD = 60

INSTRUCTIONS = """\
You prepare one short speaking exercise for one adult who learns a language alone, at home, often tired after work. They \
read your question, answer it aloud to the room, and look at your example afterwards.

- fits: false when the task is not done by speaking (flashcards, writing, reading, errands). Then leave the rest empty.
- question: one question or request in the language, at most 140 characters. Ask for one concrete thing they can tell \
from their own life or work: a moment, a person, a choice, how they do something. Not a list of duties or an overview. It must fit the task, and take one to two minutes to answer.
- words: exactly five useful words or phrases for that answer. hint is the meaning in English, say is the phrase in the \
language as they would say it, at most 40 characters. Not the easiest ones, and none that gives the whole answer away.
- begin: the first few words of a possible answer, in the language, ending with "…", at most 60 characters.
- example: a natural spoken answer in the language, two to four sentences, at most 400 characters, using some of the words. \
One way to say it, not a perfect one. It is somebody's answer: never claim that it is theirs.

Match the level they give. When they were missing words, build the exercise so that these are needed, and put them among \
the words. Do not repeat a question they already had. Use only what they tell you about their life; do not invent facts, \
names or places as theirs. Where the language shows the speaker's gender, use the masculine forms. Plain text only. Do not use tools.
"""
_TEXT = {"type": "string"}
_WORD = {"type": "object", "additionalProperties": False, "required": ["hint", "say"], "properties": {"hint": _TEXT, "say": _TEXT}}
_PARTS = {"fits": {"type": "boolean"}, "question": _TEXT, "words": {"type": "array", "items": _WORD}, "begin": _TEXT, "example": _TEXT}
SCHEMA = {"type": "object", "additionalProperties": False, "required": list(_PARTS), "properties": _PARTS}


QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=90, nothing="Nothing came back this time. START works as always.",
                    instead="START works as always.")


def language(projects: Sequence[str]) -> str | None:
    """The language a task practises: the first word of one of its projects."""
    return next((LANGUAGES[word] for p in projects if (word := (p.casefold().split() or [""])[0]) in LANGUAGES), None)


def about(task: Mapping[str, Any] | None) -> str:
    """Which task a set was made for. A path can be used again, and a task can become another one under the same path."""
    if not task:
        return ""
    said = (language(tasks.projects_of(task)), task.get("title"), task.get("dateCreated"))
    return hashlib.sha256(repr(said).encode()).hexdigest()


# --- The file ------------------------------------------------------------------------


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _whole(found: Any) -> bool:
    try:
        check(found)
    except Refused:
        return False
    return all(isinstance(found.get(part), str) for part in ("key", "about", "language"))


def load(state_dir: Path) -> dict[str, dict[str, Any]]:
    """What is damaged is left out by itself, so that it takes no answer or word along."""
    data = read_json(state_dir / "prepared.json")
    fits = {"allowed": lambda v: isinstance(v, bool), "ready": _whole, "missing": lambda v: isinstance(v, list),
            "asking": lambda v: isinstance(v, dict), "asked": lambda v: isinstance(v, list), "refused": lambda v: type(v) is int,
            "phone": lambda v: isinstance(v, list), "again": lambda v: isinstance(v, dict)}
    state = {part: {k: v for k, v in found.items() if good(v)} if isinstance(found := data.get(part), dict) else {} for part, good in fits.items()}
    for part in ("missing", "asked"):
        state[part] = {name: [w for w in words if isinstance(w, str)] for name, words in state[part].items()}
    state["again"] = {name: {word: days for word, days in words.items() if isinstance(days, list) and all(isinstance(d, str) and _day(d) for d in days)}
                      for name, words in state["again"].items()}
    state["phone"] = {name: [s for s in sets if isinstance(s, dict) and _whole(s) and s["fits"] and isinstance(s.get("id"), str)] for name, sets in state["phone"].items()}
    return state


@contextlib.contextmanager
def _change(state_dir: Path) -> Iterator[dict[str, dict[str, Any]]]:
    """The card, home and a request under way all write here. Never held while a model is asked."""
    with locked(state_dir / "prepared.lock"):
        state = load(state_dir)
        yield state
        write_state(state_dir / "prepared.json", state)


def _put(state: dict[str, dict[str, Any]], part: str, row_id: str, value: dict[str, Any]) -> None:
    state[part].pop(row_id, None)
    state[part] = dict([*state[part].items(), (row_id, value)][-MAX_TASKS:])


def allow(state_dir: Path, name: str, yes: bool) -> bool:
    if name not in LANGUAGES.values():
        return False
    with _change(state_dir) as state:
        state["allowed"][name] = yes
        state["refused"].pop(name, None)
        if not yes:
            for part in ("ready", "asking"):
                state[part] = {k: v for k, v in state[part].items() if v.get("language") != name}
            state["phone"].pop(name, None)
    return True


def begin(state_dir: Path, row_id: str, name: str, *, once: bool) -> str | None:
    """A key for one request; None when there is no yes any more. `once`: he asked to see one, which is no standing yes."""
    with _change(state_dir) as state:
        if not once and state["allowed"].get(name) is not True:
            return None
        key = uuid.uuid4().hex
        _put(state, "asking", row_id, {"key": key, "language": name})
    return key


def end(state_dir: Path, row_id: str, key: str) -> None:
    with _change(state_dir) as state:
        if state["asking"].get(row_id, {}).get("key") == key:
            del state["asking"][row_id]


def store(state_dir: Path, row_id: str, key: str, task: Mapping[str, Any], found: dict[str, Any]) -> bool:
    """False when the answer is no longer wanted: he said no, or asked again, while the model was thinking."""
    with _change(state_dir) as state:
        asking = state["asking"].get(row_id, {})
        if asking.get("key") != key:
            return False
        name = asking["language"]
        _put(state, "ready", row_id, {**found, "key": key, "about": about(task), "language": name})
        if found["fits"]:
            state["asked"][name] = [*state["asked"].get(name, []), found["question"]][-MAX_ASKED:]
    return True


def _plain(words: str) -> str:
    """To compare a word he asked for with one that came: the whole of it, with its accents."""
    return " ".join(unicodedata.normalize("NFC", words).replace("’", "'").split()).strip(" .,;:…«»“”\"").casefold()


def said(state_dir: Path, row_id: str, key: str, missing: Any) -> bool:
    """This set was used. A word he was missing is done with when it was in it, unless he names it again."""
    with _change(state_dir) as state:
        used = state["ready"].get(row_id)
        if not used or used["key"] != key or not used["fits"]:
            return False
        del state["ready"][row_id]
        _was_used(state, used, missing)
    return True


def _was_used(state: dict[str, dict[str, Any]], used: Mapping[str, Any], missing: Any) -> None:
    name, given = used["language"], {_plain(text) for word in used["words"] for text in word.values()}
    words = {_plain(w): w for part in re.split(r"[,;\n]", missing if isinstance(missing, str) else "") if (w := one_line(part, MAX_WORD))}
    kept = [w for w in state["missing"].get(name, []) if _plain(w) not in given | words.keys()]
    state["missing"][name] = [*kept, *words.values()][-MAX_MISSING:]
    state["refused"].pop(name, None)
    for word, days in state["again"].get(name, {}).items():  # it had this word, perhaps inside a longer phrase
        if any(_plain(word) in text for text in given):
            del days[:1]


def bring_back(state_dir: Path, name: str, words: Mapping[str, list[str]]) -> None:
    """Words that are wanted again on these days, instead of those before; none ends it."""
    with _change(state_dir) as state:
        state["again"].pop(name, None)
        if words:
            state["again"][name] = {word: list(days) for word, days in words.items()}


def due(state: Mapping[str, Any], name: str, today: date) -> list[str]:
    return [word for word, days in state["again"].get(name, {}).items() if days and _day(days[0]) <= today and (today - _day(days[-1])).days <= LATE_DAYS]


def put_away(state_dir: Path, row_id: str, key: str) -> int | None:
    """How often in a row something prepared for this language was put away. The set stays until it is used."""
    with _change(state_dir) as state:
        found = state["ready"].get(row_id)
        if not found or found["key"] != key:
            return None
        name = found["language"]
        state["refused"][name] = state["refused"].get(name, 0) + 1
        return state["refused"][name]


def ready(state: Mapping[str, Any], task: Mapping[str, Any]) -> dict[str, Any] | None:
    """What was prepared for this task, as long as it is still the same one."""
    found = state["ready"].get(tasks.row_id(task))
    return found if found and found["about"] == about(task) else None


def view(state: Mapping[str, Any], task: Mapping[str, Any] | None, *, full: bool = False) -> dict[str, Any] | None:
    """For the panel; None when the task is over or practises no language. `full`: with the set itself, for the card."""
    name = language(tasks.projects_of(task)) if task and tasks.is_open(task) else None
    if name is None:
        return None
    found = ready(state, task)
    found = found if found and found["fits"] else None
    return {"language": name, "allowed": state["allowed"].get(name), "ready": found is not None,
            **({"set": found and {k: found[k] for k in ("key", "question", "words", "begin", "example")}} if full else {})}


# --- For the phone (ADR 0027) ---------------------------------------------------------


def for_phone(state: Mapping[str, Any], open_tasks: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What was prepared to be said away from the laptop, as long as its task is still the same one."""
    return [one for sets in state["phone"].values() for one in sets if one["about"] == about(open_tasks.get(one["id"]))]


def phone_wants(state: Mapping[str, Any], open_tasks: Mapping[str, Mapping[str, Any]]) -> str | None:
    """The task one more should be prepared for: of a language he said yes to and has too few for, the one with the fewest."""
    have = for_phone(state, open_tasks)
    counts = {}
    for row_id, task in open_tasks.items():
        name, known = language(tasks.projects_of(task)), ready(state, task)
        if state["allowed"].get(name) is True and not (known and not known["fits"]) and sum(one["language"] == name for one in have) < FOR_PHONE:
            counts[row_id] = sum(one["id"] == row_id for one in have)
    return min(counts, key=counts.get, default=None)


def store_for_phone(state_dir: Path, row_id: str, task: Mapping[str, Any], found: dict[str, Any]) -> bool:
    name = language(tasks.projects_of(task))
    with _change(state_dir) as state:
        if state["allowed"].get(name) is not True:  # he said no while the model was thinking
            return False
        one = {**found, "key": uuid.uuid4().hex, "about": about(task), "language": name}
        if not found["fits"]:
            _put(state, "ready", row_id, one)  # so that it is not asked about again
            return False
        state["phone"][name] = [*state["phone"].get(name, []), {**one, "id": row_id}][-2 * FOR_PHONE:]
        state["asked"][name] = [*state["asked"].get(name, []), found["question"]][-MAX_ASKED:]
    return True


def said_on_phone(state_dir: Path, key: str, missing: Any) -> bool:
    with _change(state_dir) as state:
        used = next((one for sets in state["phone"].values() for one in sets if one["key"] == key), None)
        if not used:
            return False
        state["phone"][used["language"]].remove(used)
        _was_used(state, used, missing)
    return True


# --- The call ------------------------------------------------------------------------


def build_prompt(title: str, name: str, goal: str, state: Mapping[str, Any], today: date) -> str:
    missing = dict.fromkeys([*state["missing"].get(name, []), *due(state, name, today)])
    lines = [f"The language: {name}", f"The task: {one_line(title, 300)}"]
    for heading, text in (("What they wrote about this goal", goal),
                          ("Words they were missing", "\n".join(f"- {w}" for w in missing)),
                          ("Questions they already had", "\n".join(f"- {q}" for q in state["asked"].get(name, [])))):
        if text:
            lines += ["", f"## {heading}", text]
    return "\n".join(lines)


def check(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict) and raw.get("fits") is False:
        return {"fits": False}
    try:
        words = [{key: one_line(word[key], MAX_WORD + 1) for key in ("hint", "say")} for word in raw["words"]]
        texts = {key: one_line(raw[key], most + 1) for key, most in LONGEST.items()}
    except (TypeError, KeyError) as error:
        raise Refused("model_invalid_output") from error
    if not WORDS[0] <= len(words) <= WORDS[1] or not all(0 < len(text) <= MAX_WORD for word in words for text in word.values()) or \
            not all(0 < len(texts[key]) <= most for key, most in LONGEST.items()):
        raise Refused("model_invalid_output")
    return {"fits": True, **texts, "words": words}

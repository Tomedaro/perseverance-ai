"""Something to say, prepared for a speaking task before the user begins (change 0027, ADR 0019).

For a project that is a language, once the user said yes: a question to answer aloud, words to guess, a way to begin, and an
example that is shown afterwards. `day.prepare_task` makes the call. Everything is one private file in the panel's state:

    allowed   by language: what the user answered
    sets      by task: what is ready, until it was used
    missing   by language: words the user said he was missing, until one of the next sets brought them back
    asked     by language: the last questions, so that they are not repeated
    refused   by language: how often in a row a set was put away
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from .files import Refused, one_line, read_json, write_state
from .model import Question

LANGUAGES = {name: language for language, names in {
    "French": "french français francais французский", "English": "english anglais английский", "German": "german deutsch немецкий",
    "Spanish": "spanish español испанский", "Italian": "italian italiano итальянский", "Chinese": "chinese mandarin 中文 китайский",
    "Russian": "russian русский", "Japanese": "japanese 日本語 японский", "Portuguese": "portuguese português португальский",
}.items() for name in names.split()}
MAX_SETS, MAX_MISSING, MAX_ASKED = 30, 12, 6
WORDS = (3, 6)  # how many are taken; five are asked for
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


# --- The file ------------------------------------------------------------------------


def load(state_dir: Path) -> dict[str, dict[str, Any]]:
    data = read_json(state_dir / "prepared.json")
    return {part: value if isinstance(value := data.get(part), dict) else {} for part in ("allowed", "sets", "missing", "asked", "refused")}


def _save(state_dir: Path, state: dict[str, Any]) -> None:
    write_state(state_dir / "prepared.json", state)


def allow(state_dir: Path, name: str, yes: bool) -> bool:
    if name not in LANGUAGES.values():
        return False
    state = load(state_dir)
    state["allowed"][name] = yes
    state["refused"].pop(name, None)
    if not yes:
        state["sets"] = {k: v for k, v in state["sets"].items() if v["language"] != name}
    _save(state_dir, state)
    return True


def store(state_dir: Path, row_id: str, name: str, found: dict[str, Any], brought: list[str]) -> None:
    state = load(state_dir)
    state["sets"].pop(row_id, None)
    state["sets"] = dict([*state["sets"].items(), (row_id, {**found, "language": name, "brought": brought})][-MAX_SETS:])
    if found["fits"]:
        state["asked"][name] = [*state["asked"].get(name, []), found["question"]][-MAX_ASKED:]
    _save(state_dir, state)


def said(state_dir: Path, row_id: str, missing: Any) -> bool:
    """The set was used. The words it brought back are done with; the ones missing now come next time."""
    state = load(state_dir)
    used = state["sets"].pop(row_id, None)
    if used is None:
        return False
    name = used["language"]
    words = [w for part in re.split(r"[,;\n]", missing if isinstance(missing, str) else "") if (w := one_line(part, 60))]
    kept = [w for w in state["missing"].get(name, []) if w not in used["brought"] and w not in words]
    state["missing"][name] = [*kept, *words][-MAX_MISSING:]
    state["refused"].pop(name, None)
    _save(state_dir, state)
    return True


def put_away(state_dir: Path, row_id: str) -> int | None:
    """How often in a row something prepared for this language was put away. The set stays until it is used."""
    state = load(state_dir)
    if row_id not in state["sets"]:
        return None
    name = state["sets"][row_id]["language"]
    state["refused"][name] = state["refused"].get(name, 0) + 1
    _save(state_dir, state)
    return state["refused"][name]


def view(state: Mapping[str, Any], row_id: str, projects: Sequence[str], *, full: bool = False) -> dict[str, Any] | None:
    """For the panel; None when the task practises no language. `full`: with the set itself, for the card."""
    name = language(projects)
    if name is None:
        return None
    ready = state["sets"].get(row_id)
    ready = ready if ready and ready["fits"] else None
    return {"language": name, "allowed": state["allowed"].get(name), "ready": ready is not None,
            **({"set": ready and {k: ready[k] for k in ("question", "words", "begin", "example")}} if full else {})}


# --- The call ------------------------------------------------------------------------


def build_prompt(title: str, name: str, goal: str, state: Mapping[str, Any]) -> str:
    lines = [f"The language: {name}", f"The task: {one_line(title, 300)}"]
    for heading, text in (("What they wrote about this goal", goal),
                          ("Words they were missing", "\n".join(f"- {w}" for w in state["missing"].get(name, []))),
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

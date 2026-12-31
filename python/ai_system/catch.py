"""Catch (changes 0018, 0019): thoughts saved on the phone or the laptop, each with one short answer.

Everything lives in `Perseverance/Catch/` in the synced vault, and every file has one writer:

    thoughts/<id>.json                            the device that caught it
    answers/<id>.json                             the laptop
    plans/<id>.json                               the laptop: the task made from a thought
    titles/<id>.json                              the laptop: what a caught page calls itself
    guesses/<id>.json                             the laptop: what he thought before he saw the answer
    marks/<id>.<device>.<read|thought|ask|settled|deleted>  that device; an empty file, its name says it all
    marks/<id>.<device>.plan.<when>[.new]         that device asks for a task: `someday`, a day, or a day and time

Only the text of a thought that is not private reaches the model, and a bare link only when he asks. No text is logged, and none is kept elsewhere
except the title of a task the user asked for.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterator

from . import cli, settings, titles
from .attic import Attic, address, kind
from .files import Refused, Told, locked, one_line, read_json, write_json, write_state
from .model import COUNCIL, DAILY_CALLS, Question, problem
from .notes import Target, resolve_note, target_uri
from .reminders import mark_planned
from .tasks import TaskProposal, clean_title, create_task, tasks_folder

FOLDER = "Perseverance/Catch"
DEVICE = "laptop"
MAX_TEXT = 8_000
MAX_LEAD, MAX_WHY = 300, 2_000  # an answer beyond these is not shown
MAX_GUESS = 300
TURNED = ("knew", "partly", "new")  # what he says about his guess, once he saw the answer
MAX_FAILURES = 3
EARLIER_SHOWN = 30
PAGE = 30  # what one search gives at a time

_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
_FILE = re.compile(rf"({_ID})\.json")
_MARK = re.compile(rf"({_ID})\.(phone|laptop)\.(read|thought|ask|settled|deleted)")
_ASK = re.compile(rf"({_ID})\.(phone|laptop)\.plan\.(someday|[0-9T-]+)(\.new)?")
_LINK = re.compile(r"https?://\S+(\s+https?://\S+)*", re.IGNORECASE)
_WHEN = re.compile(r"(\d{4}-\d\d-\d\d)(?:T(\d\d)(\d\d))?")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

INSTRUCTIONS = COUNCIL + """
The message is a thought this person jotted down in passing. They will read your answer later, on a phone, and \
cannot reply to it.

Give three fields:
- lead: one line they can use at once, at most 100 characters.
- why: one to three short sentences, at most 60 words. Give the reason, and a concrete example if it helps.
- plan: null, or what they mean to do.

What fits depends on the thought:
- A question: answer it. For a question about wording in a foreign language, put the right wording in the lead.
- An idea or a plan: one honest remark, or one small way to try it. Never make it an obligation.
- A feeling or an observation: one specific, humane remark. No diagnosis, and no advice they did not ask for.
- Unclear: say what you took it to mean, and answer that.

plan is for something this person could put in their schedule and do themselves: an errand, a visit, a call, a piece \
of work. It is null for a question, a feeling, an observation, something someone else does, and a wish without a \
decision ("maybe one day", "it would be nice to"). It never changes lead and why; those stay a remark. Its fields:
- sure: true when they clearly mean to do it, also when no day is given ("buy a towel"). False when it could be \
either a decision or only an idea.
- title: the action in a few words, in the language of the thought, without the day or time.
- day: only what the thought says. "+0" is today or tonight, "+1" tomorrow, "+14" in two weeks. A weekday is its \
English name in lower case. A date is "MM-DD". Empty when no day is said or it is vague ("next week", "soon").
- time: "HH:MM" in 24 hours when a time is said; "morning", "afternoon" or "evening" when only that is said; else empty.
You do not know today's date: never work out a date yourself, and never guess a day or a time.

If you do not know, or the answer depends on current facts, on a place or on personal details you were not given, \
say so in the lead and say how to find out. Never invent anything. If something may be dangerous or urgent, say \
plainly whom to contact.

Write in the language the thought is written in. Use plain text: no Markdown, lists, emoji, greeting or closing \
question. Do not use tools.
"""
_TEXT = {"type": "string"}
_PLAN = {"type": "object", "additionalProperties": False, "required": ["sure", "title", "day", "time"],
         "properties": {"sure": {"type": "boolean"}, "title": _TEXT, "day": _TEXT, "time": _TEXT}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["lead", "why", "plan"],
          "properties": {"lead": _TEXT, "why": _TEXT, "plan": {"anyOf": [{"type": "null"}, _PLAN]}}}


QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=180, nothing="")
# The whole run would fail the same way: stop, keep the thoughts waiting, and say why.
STOPS = {
    "model_usage_limit": "Answers continue when it resets.",
    "model_not_logged_in": "",
    "model_network_error": "Answers continue when it’s back.",
    "model_unavailable": "",
    "model_tool_missing": "",
}


def _why_stopped(code: str | None) -> str | None:
    if code == "daily_limit":
        return f"{DAILY_CALLS} answers today is the limit. The rest continue tomorrow."
    return f"{problem(code)} {STOPS[code]}".strip() if code in STOPS else None


@dataclass(frozen=True)
class Thought:
    id: str
    text: str
    device: str
    private: bool
    at: datetime
    day: date  # on the device that caught it

    @property
    def link(self) -> bool:
        """Nothing but addresses. A model could only guess what is there, and an address can hold a key."""
        return _LINK.fullmatch(self.text.strip()) is not None


@dataclass(frozen=True)
class Ask:
    """One press on ADD TO PLAN."""

    name: str
    scheduled: str | None
    new: bool  # a task with this title exists: use another title
    at: float


def parse_when(when: str) -> str | None:
    """`someday` (None), `2026-12-27` or `2026-12-27T1030`, as TaskNotes writes it."""
    if when == "someday":
        return None
    match = _WHEN.fullmatch(when)
    if not match:
        raise Told("That isn’t a day.")
    scheduled = match[1] + (f"T{match[2]}:{match[3]}" if match[2] else "")
    try:
        datetime.fromisoformat(scheduled)
    except ValueError as error:
        raise Told("That isn’t a day.") from error
    return scheduled


class Store:
    def __init__(self, vault: Path) -> None:
        self.vault = Path(vault)
        self.root = self.vault / FOLDER

    def marks(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {"read": set(), "thought": set(), "ask": set(), "settled": set(), "deleted": set()}
        with contextlib.suppress(FileNotFoundError):
            for path in (self.root / "marks").iterdir():
                if match := _MARK.fullmatch(path.name):
                    found[match[3]].add(match[1])
        return found

    def asks(self) -> dict[str, list[Ask]]:
        found: dict[str, list[Ask]] = {}
        with contextlib.suppress(FileNotFoundError):
            for path in (self.root / "marks").iterdir():
                if match := _ASK.fullmatch(path.name):
                    with contextlib.suppress(Told, FileNotFoundError):
                        found.setdefault(match[1], []).append(
                            Ask(path.name, parse_when(match[3]), bool(match[4]), path.stat().st_mtime))
        return found

    def mark(self, id: str, kind: str) -> None:
        folder = self.root / "marks"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{id}.{DEVICE}.{kind}").touch()

    def unmark(self, id: str, kind: str) -> None:
        (self.root / "marks" / f"{id}.{DEVICE}.{kind}").unlink(missing_ok=True)

    def title(self, id: str) -> str:
        """What the page calls itself, when it was asked and had a name."""
        value = read_json(self.root / "titles" / f"{id}.json").get("title")
        return value if isinstance(value, str) else ""

    def rows(self, state: State, thoughts: list[Thought]) -> Iterator[dict[str, Any]]:
        return _rows(self, state, thoughts)

    def thoughts(self) -> list[Thought]:
        """Newest first, without deleted ones."""
        return self.read()[0]

    def read(self) -> tuple[list[Thought], int]:
        """`thoughts`, and how many more files there are that cannot be read: still arriving, or damaged."""
        deleted, found, unread = self.marks()["deleted"], [], 0
        paths: list[Path] = []
        with contextlib.suppress(FileNotFoundError):  # nothing was ever caught; a folder that may not be read is an error
            paths = [p for p in (self.root / "thoughts").iterdir() if (m := _FILE.fullmatch(p.name)) and m[1] not in deleted]
        for path in paths:
            value, id = read_json(path), path.stem
            text = value.get("text")
            if value.get("schema_version") != "catch_thought.v1" or value.get("id") != id or \
                    not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
                unread += path.is_file()  # not when it was deleted just now
                continue
            try:
                caught = datetime.fromisoformat(value["created_at"])
            except (KeyError, TypeError, ValueError):
                caught = datetime.fromtimestamp(path.stat().st_mtime)
            # Anything but an explicit "not private" counts as private.
            found.append(Thought(id, text, "phone" if value.get("device") == "phone" else "laptop",
                                 value.get("private") is not False, caught.astimezone(), caught.date()))
        return sorted(found, key=lambda t: (t.at, t.id), reverse=True), unread

    def answer(self, id: str) -> dict[str, Any] | None:
        value = read_json(self.root / "answers" / f"{id}.json")
        if isinstance(value.get("lead"), str) and isinstance(value.get("why"), str):
            return {"lead": value["lead"], "why": value["why"], "plan": value.get("plan")}
        return None

    def guess(self, id: str) -> dict[str, str] | None:
        value = read_json(self.root / "guesses" / f"{id}.json")
        return {"text": value["text"], "turned": value.get("turned", "")} if isinstance(value.get("text"), str) else None

    def keep_guess(self, id: str, text: str, turned: str = "") -> None:
        write_json(self.root / "guesses" / f"{id}.json", {"schema_version": "catch_guess.v1", "id": id, "text": text, "turned": turned})

    def record(self, id: str) -> dict[str, Any]:
        """What became of a request: `adding`, `added`, or `exists` when the title was taken; empty without one."""
        return read_json(self.root / "plans" / f"{id}.json")

    def add(self, text: str, private: bool) -> str:
        text = text.strip()
        if not text:
            raise Told("Write something first.")
        if len(text) > MAX_TEXT:
            raise Told(f"That’s too long to catch ({MAX_TEXT} characters at most).")
        id = str(uuid.uuid4())
        write_json(self.root / "thoughts" / f"{id}.json",
                   {"schema_version": "catch_thought.v1", "id": id, "device": DEVICE,
                    "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "private": private, "text": text})
        return id

    def purge(self) -> None:
        """Remove what was deleted on any device, also when a late sync brought it back."""
        for id in self.marks()["deleted"]:
            for folder in ("thoughts", "answers", "plans", "titles", "guesses"):
                (self.root / folder / f"{id}.json").unlink(missing_ok=True)


class State:
    """Private to the laptop: calls today, failures per thought, and why answering stopped. No text."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.path = folder / "catch.json"

    def read(self) -> dict[str, Any]:
        value, today = read_json(self.path), date.today().isoformat()
        return {"day": today, "calls": value.get("calls", 0) if value.get("day") == today else 0,
                "failures": value.get("failures", {}), "problem": value.get("problem")}

    @contextlib.contextmanager
    def change(self) -> Iterator[dict[str, Any]]:
        with self.lock("catch-state.lock"):
            value = self.read()
            yield value
            write_state(self.path, value)

    def lock(self, name: str, *, wait: bool = True) -> contextlib.AbstractContextManager[bool]:
        return locked(self.folder / name, wait=wait)


def resolve_day(said: Any, caught: date) -> date | None:
    """The day the thought meant, counted from the day it was caught, not from the day it is answered."""
    said = said.strip().lower() if isinstance(said, str) else ""
    if match := re.fullmatch(r"\+(\d{1,3})", said):
        return caught + timedelta(days=int(match[1]))
    if said in _WEEKDAYS:  # the next one; on a Sunday, "Sunday" is a week away
        return caught + timedelta(days=(_WEEKDAYS.index(said) - caught.weekday() - 1) % 7 + 1)
    if match := re.fullmatch(r"(\d\d)-(\d\d)", said):
        for year in range(caught.year, caught.year + 9):  # 29 February can be eight years away
            with contextlib.suppress(ValueError):
                if (day := date(year, int(match[1]), int(match[2]))) >= caught:
                    return day
    return None


def _plan(raw: Any, caught: date) -> dict[str, Any] | None:
    """A plan the user can check. An unusable one is dropped; the remark still stands."""
    if not isinstance(raw, dict) or not isinstance(raw.get("title"), str):
        return None
    title = clean_title(raw["title"])
    if not title:
        return None
    day, time = resolve_day(raw.get("day"), caught), raw.get("time")
    time = settings.PARTS.get(time, time) if isinstance(time, str) else ""
    return {"sure": raw.get("sure") is True, "title": title, "day": day.isoformat() if day else "",
            "time": time if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time) else ""}


def _checked(raw: Any, caught: date) -> dict[str, Any]:
    lead, why = (raw.get("lead"), raw.get("why")) if isinstance(raw, dict) else (None, None)
    if not isinstance(lead, str) or not isinstance(why, str) or not 0 < len(one_line(lead, MAX_LEAD + 1)) <= MAX_LEAD or len(why) > MAX_WHY:
        raise Refused("model_invalid_output")
    return {"lead": one_line(lead, MAX_LEAD), "why": why.strip(), "plan": _plan(raw.get("plan"), caught)}


def _unanswered(record: dict[str, Any] | None, asks: list[Ask]) -> list[Ask]:
    return [ask for ask in asks if not record or ask.name not in record["tried"]]


def add_plans(store: Store, state: State) -> None:
    """Create the tasks that were asked for: at most one per thought, also after a crash."""
    with state.lock("catch-plan.lock"):
        # Never a private one: the titles of tasks go to a model when a day is drafted.
        known = {t.id: t.text for t in store.thoughts() if not t.private}
        for id, asks in store.asks().items():
            record, path = store.record(id), store.root / "plans" / f"{id}.json"
            # Without a plan in the answer the task is called what he wrote: he pressed PLAN IT in the attic.
            plan = (store.answer(id) or {}).get("plan") or {"title": clean_title(one_line(known.get(id, ""), 80))}
            if id not in known or not plan["title"] or (record and record["state"] == "added"):
                continue
            if not record or record["state"] != "adding":
                fresh = _unanswered(record, asks)
                if not fresh:
                    continue
                ask, title = max(fresh, key=lambda a: (a.at, a.name)), plan["title"]
                if ask.new:
                    day = date.fromisoformat(ask.scheduled[:10]) if ask.scheduled else date.today()
                    title += f" {day.day} {day.strftime('%b')}"
                # Written before the task: after a crash, the same task is recognised by its creation time.
                record = {"schema_version": "catch_plan.v1", "id": id, "state": "adding", "title": title,
                          "scheduled": ask.scheduled, "tried": [a.name for a in asks],
                          "created": datetime.now().astimezone().isoformat(timespec="milliseconds")}
                write_json(path, record)
            task = TaskProposal(record["title"], record["scheduled"])
            note = f"{tasks_folder(store.vault)}/{task.title}.md"
            try:
                create_task(store.vault, task, created=datetime.fromisoformat(record["created"]))
            except Refused as error:
                if error.code != "task_exists":
                    raise
                if record["created"] not in (store.vault / note).read_text(encoding="utf-8", errors="replace"):
                    write_json(path, {**record, "state": "exists"})
                    continue
            write_json(path, {**record, "state": "added", "note": note})
            if record["scheduled"]:
                mark_planned(state.folder, record["scheduled"][:10])


def _add_plans_if_possible(store: Store, state: State) -> None:
    try:
        add_plans(store, state)
    except (OSError, Refused) as error:  # answers go on; the next run tries again
        print(f"perseverance-catch: plan: {getattr(error, 'code', type(error).__name__)}", file=sys.stderr)


def ask_titles(store: Store, state: State, fetch: Callable[[str], str] = titles.fetch) -> None:
    """Each caught page is asked for its title once (ADR 0023). Never for a private thought."""
    for thought in store.thoughts():
        path = store.root / "titles" / f"{thought.id}.json"
        page = address(thought.text)
        if thought.private or not page or path.exists():
            continue
        failed = f"title {thought.id}"
        with state.change() as value:  # counted before the visit, so a crash cannot lead to endless ones
            tries = value["failures"].get(failed, 0) + 1
            value["failures"][failed] = tries
        try:
            found = fetch(page)
        except Refused as error:
            print(f"perseverance-catch: {error.code}", file=sys.stderr)
            if error.code == "page_unreachable" and tries < MAX_FAILURES:
                continue
            found = ""
        if any(t.id == thought.id for t in store.thoughts()):  # not deleted meanwhile
            write_json(path, {"schema_version": "catch_title.v1", "id": thought.id, "title": found})
        with state.change() as value:
            value["failures"].pop(failed, None)


def answer_waiting(store: Store, state: State, model: Any, fetch: Callable[[str], str] = titles.fetch) -> int:
    """Answer what is waiting, oldest first, one call at a time. A second run leaves it to the first."""
    done = 0
    _add_plans_if_possible(store, state)  # before the lock: a request need not wait for another run's answers
    with state.lock("catch-answer.lock", wait=False) as mine:
        if not mine:
            return 0
        store.purge()
        ask_titles(store, state, fetch)
        tried: set[str] = set()
        while True:
            now, asked = state.read(), store.marks()["ask"]
            waiting = [t for t in reversed(store.thoughts())
                       if not t.private and (not t.link or t.id in asked) and t.id not in tried and store.answer(t.id) is None
                       and now["failures"].get(t.id, 0) < MAX_FAILURES]
            if not waiting:
                break
            if now["calls"] >= DAILY_CALLS:
                with state.change() as value:
                    value["problem"] = "daily_limit"
                return done
            thought = waiting[0]
            tried.add(thought.id)
            # Counted before the call, so a crash cannot lead to endless calls.
            with state.change() as value:
                value["calls"] += 1
                value["failures"][thought.id] = value["failures"].get(thought.id, 0) + 1
            try:
                answer = _checked(model.propose(thought.text), thought.day)
            except Refused as error:
                print(f"perseverance-catch: {error.code}", file=sys.stderr)
                if error.code not in STOPS:
                    continue
                with state.change() as value:
                    value["calls"] = max(0, value["calls"] - 1)
                    value["failures"].pop(thought.id, None)
                    value["problem"] = error.code
                return done
            # Deleted meanwhile: the mark arrived, or the file went.
            if any(t.id == thought.id for t in store.thoughts()):
                write_json(store.root / "answers" / f"{thought.id}.json",
                           {"schema_version": "catch_answer.v1", "id": thought.id,
                            "answered_at": datetime.now().astimezone().isoformat(timespec="seconds"), **answer})
                done += 1
            store.purge()
            _add_plans_if_possible(store, state)
            with state.change() as value:
                value["failures"].pop(thought.id, None)
                value["problem"] = None
        known = {t.id for t in store.thoughts()}
        with state.change() as value:
            value["failures"] = {id: n for id, n in value["failures"].items() if id.removeprefix("title ") in known}
            value["problem"] = None
    return done


def _when(at: datetime, now: datetime) -> str:
    days = (now.date() - at.date()).days
    if days == 0:
        return at.strftime("%H:%M")
    return "yesterday" if days == 1 else at.strftime("%a %d %b").upper()


def _task(store: Store, record: dict[str, Any]) -> dict[str, Any]:
    note = record["note"]
    return {"title": record["title"], "scheduled": record["scheduled"],
            "uri": target_uri(store.vault, Target(note)) if resolve_note(store.vault, note) else ""}


def _rows(store: Store, state: State, thoughts: list[Thought]) -> Iterator[dict[str, Any]]:
    now, private_state, marks, asks = datetime.now().astimezone(), state.read(), store.marks(), store.asks()
    for thought in thoughts:
        answer = None if thought.private else store.answer(thought.id)
        plan = answer["plan"] if answer else None
        record = store.record(thought.id)
        if thought.private:
            status = "private"
        elif record.get("state") == "added":
            status = "added"
        elif not answer and thought.link and thought.id not in marks["ask"]:
            status = "link"  # kept as it is until he asks
        elif not answer:
            status = "failed" if private_state["failures"].get(thought.id, 0) >= MAX_FAILURES else "waiting"
        elif plan and ((record and record["state"] == "adding") or _unanswered(record, asks.get(thought.id, []))):
            status = "adding"
        elif plan and plan["sure"] and thought.id not in marks["thought"]:
            status = "plan"  # stays in sight until it is decided
        else:
            status = "read" if thought.id in marks["read"] | marks["thought"] else "ready"
        yield {"id": thought.id, "text": thought.text, "from": thought.device, "when": _when(thought.at, now),
               "at": int(thought.at.timestamp()), "state": status, "lead": "", "why": "", "plan": None, **(answer or {}),
               "task": _task(store, record) if status == "added" else None,
               "clash": record["title"] if record and record["state"] == "exists" else ""}


def view(store: Store, state: State) -> dict[str, Any]:
    current, earlier, thoughts = [], [], store.thoughts()
    settled = store.marks()["settled"]
    for thought, row in zip(thoughts, _rows(store, state, thoughts), strict=True):
        over = row["state"] in ("private", "read", "added") or row["id"] in settled or (row["state"] == "link" and thought.day != date.today())
        # The answer to a question of his waits until he has guessed, or asked for it; till then the panel does not have it.
        row["asks"] = row["state"] == "ready" and kind(thought) == "question"
        if row["asks"]:
            row.update(lead="", why="", plan=None)
        (earlier if over else current).append(row)
    earlier, folded = earlier[:EARLIER_SHOWN], len(earlier)
    for row in current + earlier:
        row["guess"] = store.guess(row["id"])
    waiting = any(row["state"] == "waiting" for row in current)
    return {"version": 1, "rows": current, "earlier": earlier, "earlier_total": folded,
            "problem": _why_stopped(state.read()["problem"]) if waiting else None}


def _fold(text: str) -> str:
    """For comparing only: “francais” finds « français », and « елка » finds « Ёлка »."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()


def find(store: Store, state: State, words: str = "", *, private: bool = False, before: str = "") -> dict[str, Any]:
    """Everything that was caught, newest first; with `words`, what has all of them, in the thought or in its answer.

    The files are read for each question: there is no index, and nothing is logged. Private thoughts are only counted until
    he asks for them. `before` is the `next` of the page above: a place in time, so that what is caught or deleted
    meanwhile moves nothing."""
    wanted, (thoughts, unread) = _fold(words).split(), store.read()
    found = []
    for thought in thoughts:
        answer = (None if thought.private or not wanted else store.answer(thought.id)) or {"lead": "", "why": ""}
        text = _fold("\n".join((thought.text, answer["lead"], answer["why"])))
        if all(word in text for word in wanted):
            found.append(thought)
    shown = [t for t in found if private or not t.private]
    page = shown
    if before:
        at, _, id = before.partition(" ")
        page = [t for t in shown if (t.at, t.id) < (datetime.fromisoformat(at), id)]
    rest, page = len(page) > PAGE, page[:PAGE]
    return {"version": 1, "ok": True, "rows": list(_rows(store, state, page)), "total": len(shown), "private": len(found) - len(shown),
            "unread": unread, "next": f"{page[-1].at.isoformat()} {page[-1].id}" if rest else ""}


def _run(args: argparse.Namespace) -> dict[str, Any]:
    vault, state = args.vault.expanduser(), State(settings.state_dir())
    store, command = Store(vault), args.command
    if not vault.is_dir():
        raise Told("Couldn’t find your notes folder.")

    def asked() -> dict[str, Any]:
        return json.loads(sys.stdin.read(64 * 1024))

    if command == "view":
        return view(store, state)
    if command == "find":
        wanted = asked()
        return find(store, state, str(wanted.get("words", "")), private=wanted.get("private") is True, before=str(wanted.get("before", "")))
    if command in ("attic", "decide", "undecide"):
        attic = Attic(store, state, add_plans)
        if command == "attic":
            wanted = asked()
            return attic.view(box=wanted.get("box") is True, papers=wanted.get("papers"))
        return {"ok": True, "said": attic.undo() if command == "undecide" else attic.decide(asked())}
    if command == "answer":
        # The watched folders must exist for the service to notice the first thought.
        for folder in ("thoughts", "answers", "marks", "plans", "titles"):
            (store.root / folder).mkdir(parents=True, exist_ok=True)
        answer_waiting(store, state, QUESTION.model())
    elif command == "add":
        store.add(sys.stdin.read(), args.private)
    elif not any(t.id == args.id for t in store.thoughts()):
        raise Told("That thought is already gone.")
    elif command in ("read", "thought", "ask"):
        store.mark(args.id, command)
    elif command == "guess":
        text = one_line(sys.stdin.read(), MAX_GUESS)
        if not text:
            raise Told("Write what you think first.")
        store.keep_guess(args.id, text)
        store.mark(args.id, "read")
    elif command == "turned":
        guess = store.guess(args.id)
        if guess is None:
            raise Told("There is no guess of yours.")
        store.keep_guess(args.id, guess["text"], "" if guess["turned"] == args.turned else args.turned)  # again takes it back
    elif command == "plan":
        scheduled = parse_when(args.when)
        if scheduled and date.fromisoformat(scheduled[:10]) < date.today():
            raise Told("That day has passed. Pick another one.")
        store.mark(args.id, f"plan.{args.when}" + (".new" if args.new else ""))
        add_plans(store, state)
        record = store.record(args.id)
        if not record:
            raise Told("There is no plan in that thought.")
        if record["state"] == "exists":
            raise Told(f"You already have a task called “{record['title']}”.")
    elif command == "delete":
        store.mark(args.id, "deleted")
        store.purge()
    else:
        with state.change() as value:
            value["failures"].pop(args.id, None)
    return {"ok": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-catch", description="Catch a thought, find an answer")
    parser.add_argument("--vault", type=Path, default=settings.VAULT)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("view", help="thoughts and answers as JSON")
    commands.add_parser("find", help="search everything caught; {words, private, before} as JSON on standard input, so that no "
                                     "word shows in the list of processes")
    commands.add_parser("attic", help="everything by its corner, and the round; {box, papers} as JSON on standard input: also what is "
                                      "private; the papers of a round under way")
    commands.add_parser("decide", help="what he decided about one of them; {what, id, shelf, opened} as JSON on standard input")
    commands.add_parser("undecide", help="take the last decision back")
    commands.add_parser("answer", help="answer the thoughts that are waiting")
    commands.add_parser("add", help="catch the text on standard input").add_argument("--private", action="store_true")
    for name in ("read", "thought", "ask", "delete", "retry", "plan", "guess", "turned"):
        commands.add_parser(name).add_argument("id")
    commands.choices["turned"].add_argument("turned", choices=TURNED)
    commands.choices["plan"].add_argument("when", help="someday, 2026-12-27 or 2026-12-27T1030")
    commands.choices["plan"].add_argument("--new", action="store_true", help="use another title: this one is taken")
    args = parser.parse_args(argv)
    result = cli.answered("perseverance-catch", lambda: _run(args), "Couldn’t reach your notes. Nothing was changed.")
    if args.command != "answer":  # nobody reads what the service says; why it stopped is in the log
        cli.emit(result)
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())

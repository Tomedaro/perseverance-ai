"""Catch (changes 0018, 0019): thoughts saved on the phone or the laptop, each with one short answer.

Everything lives in `Perseverance/Catch/` in the synced vault, and every file has one writer:

    thoughts/<id>.json                            the device that caught it
    answers/<id>.json                             the laptop
    plans/<id>.json                               the laptop: the task made from a thought
    marks/<id>.<device>.<read|thought|deleted>    that device; an empty file, its name says it all
    marks/<id>.<device>.plan.<when>[.new]         that device asks for a task: `someday`, a day, or a day and time

Only the text of a thought that is not private reaches the model. No text is logged, and none is kept elsewhere
except the title of a task the user asked for.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from .planning import _TITLE_BAD, CodexModel, PlanningUnavailable, TaskProposal, create_task, tasks_folder
from .planning_cli import DEFAULT_VAULT
from .today import Target, resolve_note, target_uri

FOLDER = "Perseverance/Catch"
DEVICE = "laptop"
MAX_TEXT = 8_000
MAX_FILE = 64 * 1024
DAILY_CALLS = 40
MAX_FAILURES = 3
EARLIER_SHOWN = 30
MODEL = "gpt-6.1-terra"

_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
_FILE = re.compile(rf"({_ID})\.json")
_MARK = re.compile(rf"({_ID})\.(phone|laptop)\.(read|thought|deleted)")
_ASK = re.compile(rf"({_ID})\.(phone|laptop)\.plan\.(someday|[0-9T-]+)(\.new)?")
_WHEN = re.compile(r"(\d{4}-\d\d-\d\d)(?:T(\d\d)(\d\d))?")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
PARTS = {"morning": "09:00", "afternoon": "14:00", "evening": "19:00"}

INSTRUCTIONS = """\
You are the Council: a small circle of scientists and engineers who want one person to become capable and to live \
well. You speak with one voice: warm, exact and direct. You never flatter.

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

# The whole run would fail the same way: stop, keep the thoughts waiting, and say why.
STOPS = {
    "model_usage_limit": "ChatGPT’s usage limit is reached. Answers continue when it resets.",
    "model_not_logged_in": "ChatGPT is logged out. Run “codex login” in a terminal.",
    "model_network_error": "No connection to ChatGPT. Answers continue when it’s back.",
    "model_unavailable": "The chosen ChatGPT model isn’t available any more.",
    "model_tool_missing": "The answering tool is missing. Reinstall Perseverance.",
    "daily_limit": f"{DAILY_CALLS} answers today is the limit. The rest continue tomorrow.",
}


@dataclass(frozen=True)
class Thought:
    id: str
    text: str
    device: str
    private: bool
    at: datetime
    day: date  # on the device that caught it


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
        raise ValueError("That isn’t a day.")
    scheduled = match[1] + (f"T{match[2]}:{match[3]}" if match[2] else "")
    datetime.fromisoformat(scheduled)
    return scheduled


def _read_json(path: Path) -> dict[str, Any] | None:
    """A complete, regular file; anything else (still syncing, a conflict copy, a link) is skipped."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _write_new(path: Path, value: dict[str, Any]) -> None:
    """Whole or not at all; the leading dot hides the unfinished file from readers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(value, file, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


class Store:
    def __init__(self, vault: Path) -> None:
        self.vault = Path(vault)
        self.root = self.vault / FOLDER

    def marks(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {"read": set(), "thought": set(), "deleted": set()}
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
                    with contextlib.suppress(ValueError, FileNotFoundError):
                        found.setdefault(match[1], []).append(
                            Ask(path.name, parse_when(match[3]), bool(match[4]), path.stat().st_mtime))
        return found

    def mark(self, id: str, kind: str) -> None:
        folder = self.root / "marks"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{id}.{DEVICE}.{kind}").touch()

    def thoughts(self) -> list[Thought]:
        """Newest first, without deleted ones."""
        deleted, found = self.marks()["deleted"], []
        for path in (self.root / "thoughts").glob("*.json"):
            match, value = _FILE.fullmatch(path.name), None
            if match and match[1] not in deleted:
                value = _read_json(path)
            if not value or value.get("schema_version") != "catch_thought.v1" or value.get("id") != match[1]:
                continue
            text = value.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
                continue
            try:
                caught = datetime.fromisoformat(value["created_at"])
            except (KeyError, TypeError, ValueError):
                caught = datetime.fromtimestamp(path.stat().st_mtime)
            # Anything but an explicit "not private" counts as private.
            found.append(Thought(match[1], text, "phone" if value.get("device") == "phone" else "laptop",
                                 value.get("private") is not False, caught.astimezone(), caught.date()))
        return sorted(found, key=lambda t: (t.at, t.id), reverse=True)

    def answer(self, id: str) -> dict[str, Any] | None:
        value = _read_json(self.root / "answers" / f"{id}.json")
        if value and isinstance(value.get("lead"), str) and isinstance(value.get("why"), str):
            return {"lead": value["lead"], "why": value["why"], "plan": value.get("plan")}
        return None

    def record(self, id: str) -> dict[str, Any] | None:
        """What became of a request: `adding`, `added`, or `exists` when the title was taken."""
        return _read_json(self.root / "plans" / f"{id}.json")

    def add(self, text: str, private: bool) -> str:
        text = text.strip()
        if not text:
            raise ValueError("Write something first.")
        if len(text) > MAX_TEXT:
            raise ValueError(f"That’s too long to catch ({MAX_TEXT} characters at most).")
        id = str(uuid.uuid4())
        _write_new(self.root / "thoughts" / f"{id}.json",
                   {"schema_version": "catch_thought.v1", "id": id, "device": DEVICE,
                    "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "private": private, "text": text})
        return id

    def purge(self) -> None:
        """Remove what was deleted on any device, also when a late sync brought it back."""
        for id in self.marks()["deleted"]:
            for folder in ("thoughts", "answers", "plans"):
                (self.root / folder / f"{id}.json").unlink(missing_ok=True)


class State:
    """Private to the laptop: calls today, failures per thought, and why answering stopped. No text."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.path = folder / "catch.json"

    def read(self) -> dict[str, Any]:
        value = _read_json(self.path) or {}
        today = datetime.now().date().isoformat()
        return {"day": today, "calls": value.get("calls", 0) if value.get("day") == today else 0,
                "failures": value.get("failures", {}), "problem": value.get("problem")}

    @contextlib.contextmanager
    def change(self) -> Iterator[dict[str, Any]]:
        with self.lock("catch-state.lock"):
            value = self.read()
            yield value
            _write_new(self.path, value)

    @contextlib.contextmanager
    def lock(self, name: str, *, wait: bool = True) -> Iterator[bool]:
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.folder / name).open("w") as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError:
                yield False
                return
            yield True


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
    title = " ".join(_TITLE_BAD.sub(" ", raw["title"]).split())[:80].strip(" .")
    if not title:
        return None
    day, time = resolve_day(raw.get("day"), caught), raw.get("time")
    time = PARTS.get(time, time) if isinstance(time, str) else ""
    return {"sure": raw.get("sure") is True, "title": title, "day": day.isoformat() if day else "",
            "time": time if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time) else ""}


def _checked(raw: Any, caught: date) -> dict[str, Any]:
    lead, why = (raw.get("lead"), raw.get("why")) if isinstance(raw, dict) else (None, None)
    if not isinstance(lead, str) or not isinstance(why, str):
        raise PlanningUnavailable("model_invalid_output")
    lead, why = " ".join(lead.split()), why.strip()
    if not lead or len(lead) > 300 or len(why) > 2_000:
        raise PlanningUnavailable("model_invalid_output")
    return {"lead": lead, "why": why, "plan": _plan(raw.get("plan"), caught)}


def _unanswered(record: dict[str, Any] | None, asks: list[Ask]) -> list[Ask]:
    return [ask for ask in asks if not record or ask.name not in record["tried"]]


def add_plans(store: Store, state: State) -> None:
    """Create the tasks that were asked for: at most one per thought, also after a crash."""
    with state.lock("catch-plan.lock"):
        known = {t.id for t in store.thoughts()}
        for id, asks in store.asks().items():
            record, path = store.record(id), store.root / "plans" / f"{id}.json"
            plan = (store.answer(id) or {}).get("plan")
            if id not in known or not plan or (record and record["state"] == "added"):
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
                _write_new(path, record)
            task = TaskProposal(record["title"], record["scheduled"], None, "none", None, "")
            note = f"{tasks_folder(store.vault)}/{task.title}.md"
            try:
                create_task(store.vault, task, created=datetime.fromisoformat(record["created"]))
            except PlanningUnavailable as error:
                if error.code != "task_exists":
                    raise
                if record["created"] not in (store.vault / note).read_text(encoding="utf-8", errors="replace"):
                    _write_new(path, {**record, "state": "exists"})
                    continue
            _write_new(path, {**record, "state": "added", "note": note})


def _add_plans_if_possible(store: Store, state: State) -> None:
    try:
        add_plans(store, state)
    except (OSError, PlanningUnavailable) as error:  # answers go on; the next run tries again
        print(f"perseverance-catch: plan: {getattr(error, 'code', type(error).__name__)}", file=sys.stderr)


def answer_waiting(store: Store, state: State, model: Any) -> int:
    """Answer what is waiting, oldest first, one call at a time. A second run leaves it to the first."""
    done = 0
    _add_plans_if_possible(store, state)  # before the lock: a request need not wait for another run's answers
    with state.lock("catch-answer.lock", wait=False) as mine:
        if not mine:
            return 0
        store.purge()
        tried: set[str] = set()
        while True:
            now = state.read()
            waiting = [t for t in reversed(store.thoughts())
                       if not t.private and t.id not in tried and store.answer(t.id) is None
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
            except PlanningUnavailable as error:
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
                _write_new(store.root / "answers" / f"{thought.id}.json",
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
            value["failures"] = {id: n for id, n in value["failures"].items() if id in known}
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


def view(store: Store, state: State) -> dict[str, Any]:
    now, private_state, marks, asks = datetime.now().astimezone(), state.read(), store.marks(), store.asks()
    current, earlier = [], []
    for thought in store.thoughts():
        answer = None if thought.private else store.answer(thought.id)
        plan = answer["plan"] if answer else None
        record = store.record(thought.id) if plan else None
        if thought.private:
            status = "private"
        elif not answer:
            status = "failed" if private_state["failures"].get(thought.id, 0) >= MAX_FAILURES else "waiting"
        elif record and record["state"] == "added":
            status = "added"
        elif plan and ((record and record["state"] == "adding") or _unanswered(record, asks.get(thought.id, []))):
            status = "adding"
        elif plan and plan["sure"] and thought.id not in marks["thought"]:
            status = "plan"  # stays in sight until it is decided
        else:
            status = "read" if thought.id in marks["read"] | marks["thought"] else "ready"
        row = {"id": thought.id, "text": thought.text, "from": thought.device, "when": _when(thought.at, now),
               "at": int(thought.at.timestamp()), "state": status, "lead": "", "why": "", "plan": None, **(answer or {}),
               "task": _task(store, record) if status == "added" else None,
               "clash": record["title"] if record and record["state"] == "exists" else ""}
        (earlier if status in ("private", "read", "added") else current).append(row)
    waiting = any(row["state"] == "waiting" for row in current)
    return {"version": 1, "rows": current, "earlier": earlier[:EARLIER_SHOWN], "earlier_total": len(earlier),
            "problem": STOPS.get(private_state["problem"]) if waiting else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-catch", description="Catch a thought, find an answer")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("view", help="thoughts and answers as JSON")
    commands.add_parser("answer", help="answer the thoughts that are waiting")
    commands.add_parser("add", help="catch the text on standard input").add_argument("--private", action="store_true")
    for name in ("read", "thought", "delete", "retry", "plan"):
        commands.add_parser(name).add_argument("id")
    commands.choices["plan"].add_argument("when", help="someday, 2026-12-27 or 2026-12-27T1030")
    commands.choices["plan"].add_argument("--new", action="store_true", help="use another title: this one is taken")
    args = parser.parse_args(argv)
    vault = args.vault.expanduser()
    store = Store(vault)
    state = State(Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "perseverance-ai")
    try:
        if not vault.is_dir():
            raise ValueError("Couldn’t find your notes folder.")
        if args.command == "view":
            print(json.dumps(view(store, state), ensure_ascii=False))
            return 0
        if args.command == "answer":
            # The watched folders must exist for the service to notice the first thought.
            for folder in ("thoughts", "answers", "marks", "plans"):
                (store.root / folder).mkdir(parents=True, exist_ok=True)
            answer_waiting(store, state, CodexModel.from_path(
                model=os.environ.get("PERSEVERANCE_CATCH_MODEL") or MODEL, instructions=INSTRUCTIONS, schema=SCHEMA,
                timeout_seconds=180))
            return 0
        if args.command == "add":
            store.add(sys.stdin.read(), args.private)
        elif not any(t.id == args.id for t in store.thoughts()):
            raise ValueError("That thought is already gone.")
        elif args.command in ("read", "thought"):
            store.mark(args.id, args.command)
        elif args.command == "plan":
            scheduled = parse_when(args.when)
            if scheduled and date.fromisoformat(scheduled[:10]) < date.today():
                raise ValueError("That day has passed. Pick another one.")
            store.mark(args.id, f"plan.{args.when}" + (".new" if args.new else ""))
            add_plans(store, state)
            record = store.record(args.id)
            if not record:
                raise ValueError("There is no plan in that thought.")
            if record["state"] == "exists":
                raise ValueError(f"You already have a task called “{record['title']}”.")
        elif args.command == "delete":
            store.mark(args.id, "deleted")
            store.purge()
        else:
            with state.change() as value:
                value["failures"].pop(args.id, None)
        print('{"ok": true}')
        return 0
    except (OSError, ValueError, PlanningUnavailable) as error:
        # Our own messages are safe to show; a system error could name a file.
        told = str(error) if type(error) is ValueError else "Couldn’t reach your notes. Nothing was changed."
        if args.command == "answer":
            print(f"perseverance-catch: {getattr(error, 'code', type(error).__name__)}", file=sys.stderr)
        else:
            print(json.dumps({"ok": False, "error": told}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())

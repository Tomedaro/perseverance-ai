"""Catch (change 0018): thoughts saved on the phone or the laptop, each with one short answer.

Everything lives in `Perseverance/Catch/` in the synced vault, and every file has one writer:

    thoughts/<id>.json                    the device that caught it
    answers/<id>.json                     the laptop
    marks/<id>.<device>.<read|deleted>    that device; an empty file, its name says it all

Only the text of a thought that is not private reaches the model. No text is logged or kept elsewhere.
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
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from .planning import CodexModel, PlanningUnavailable
from .planning_cli import DEFAULT_VAULT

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
_MARK = re.compile(rf"({_ID})\.(phone|laptop)\.(read|deleted)")

INSTRUCTIONS = """\
You are the Council: a small circle of scientists and engineers who want one person to become capable and to live \
well. You speak with one voice: warm, exact and direct. You never flatter.

The message is a thought this person jotted down in passing. They will read your answer later, on a phone, and \
cannot reply to it.

Give two fields:
- lead: one line they can use at once, at most 100 characters.
- why: one to three short sentences, at most 60 words. Give the reason, and a concrete example if it helps.

What fits depends on the thought:
- A question: answer it. For a question about wording in a foreign language, put the right wording in the lead.
- An idea or a plan: one honest remark, or one small way to try it. Never make it an obligation.
- A feeling or an observation: one specific, humane remark. No diagnosis, and no advice they did not ask for.
- Unclear: say what you took it to mean, and answer that.

If you do not know, or the answer depends on current facts, on a place or on personal details you were not given, \
say so in the lead and say how to find out. Never invent anything. If something may be dangerous or urgent, say \
plainly whom to contact.

Write in the language the thought is written in. Use plain text: no Markdown, lists, emoji, greeting or closing \
question. Do not use tools.
"""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["lead", "why"],
          "properties": {"lead": {"type": "string"}, "why": {"type": "string"}}}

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
        self.root = Path(vault) / FOLDER

    def marks(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {"read": set(), "deleted": set()}
        with contextlib.suppress(FileNotFoundError):
            for path in (self.root / "marks").iterdir():
                if match := _MARK.fullmatch(path.name):
                    found[match[3]].add(match[1])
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
                at = datetime.fromisoformat(value["created_at"]).astimezone()
            except (KeyError, TypeError, ValueError):
                at = datetime.fromtimestamp(path.stat().st_mtime).astimezone()
            # Anything but an explicit "not private" counts as private.
            found.append(Thought(match[1], text, "phone" if value.get("device") == "phone" else "laptop",
                                 value.get("private") is not False, at))
        return sorted(found, key=lambda t: (t.at, t.id), reverse=True)

    def answer(self, id: str) -> dict[str, str] | None:
        value = _read_json(self.root / "answers" / f"{id}.json")
        if value and isinstance(value.get("lead"), str) and isinstance(value.get("why"), str):
            return {"lead": value["lead"], "why": value["why"]}
        return None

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
            for folder in ("thoughts", "answers"):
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


def _checked(raw: Any) -> dict[str, str]:
    lead, why = (raw.get("lead"), raw.get("why")) if isinstance(raw, dict) else (None, None)
    if not isinstance(lead, str) or not isinstance(why, str):
        raise PlanningUnavailable("model_invalid_output")
    lead, why = " ".join(lead.split()), why.strip()
    if not lead or len(lead) > 300 or len(why) > 2_000:
        raise PlanningUnavailable("model_invalid_output")
    return {"lead": lead, "why": why}


def answer_waiting(store: Store, state: State, model: Any) -> int:
    """Answer what is waiting, oldest first, one call at a time. A second run leaves it to the first."""
    done = 0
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
                answer = _checked(model.propose(thought.text))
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


def view(store: Store, state: State) -> dict[str, Any]:
    now, private_state, read = datetime.now().astimezone(), state.read(), store.marks()["read"]
    current, earlier = [], []
    for thought in store.thoughts():
        answer = None if thought.private else store.answer(thought.id)
        if thought.private:
            status = "private"
        elif answer:
            status = "read" if thought.id in read else "ready"
        else:
            status = "failed" if private_state["failures"].get(thought.id, 0) >= MAX_FAILURES else "waiting"
        row = {"id": thought.id, "text": thought.text, "from": thought.device, "when": _when(thought.at, now),
               "at": int(thought.at.timestamp()),
               "state": status, "lead": "", "why": "", **(answer or {})}
        (earlier if status in ("private", "read") else current).append(row)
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
    for name in ("read", "delete", "retry"):
        commands.add_parser(name).add_argument("id")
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
            for folder in ("thoughts", "answers", "marks"):
                (store.root / folder).mkdir(parents=True, exist_ok=True)
            answer_waiting(store, state, CodexModel.from_path(
                model=os.environ.get("PERSEVERANCE_CATCH_MODEL") or MODEL, instructions=INSTRUCTIONS, schema=SCHEMA,
                timeout_seconds=180))
            return 0
        if args.command == "add":
            store.add(sys.stdin.read(), args.private)
        elif not any(t.id == args.id for t in store.thoughts()):
            raise ValueError("That thought is already gone.")
        elif args.command == "read":
            store.mark(args.id, "read")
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

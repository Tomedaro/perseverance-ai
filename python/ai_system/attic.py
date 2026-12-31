"""The attic (docs/features/attic.md): what was caught, by kind, and the evening round.

A thought that is settled leaves its corner. It is not deleted: the case still finds it. What he decides here can be
undone, the last one at a time.
"""
from __future__ import annotations

import os
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from . import settings
from .files import Told, locked, read_json, replace_file, write_state
from .notes import ensure_inside, resolve_note
from .tasks import clean_title, read_note

KINDS = ("question", "link", "word", "remark", "private")
REST_DAYS = 7      # something left as it is is not offered again before
DESK_DAYS = 7      # the Desk joins the round once a week
MAX_ROWS = 2_000
MAX_NOTE = 1024 * 1024
MAX_PAPERS = 5     # of the Desk in one round
MAX_LOOK = 64 * 1024   # as much of a paper is read to show how it begins
LOOK_LINES, LOOK_WIDTH = 7, 160
OBSIDIAN_SAVES = 2.5   # seconds: it writes what he typed up to two seconds later, and loses it when the note has moved by then
_PICTURE = re.compile(r"!\[\[([^\]|#]+?\.(?:png|jpe?g|webp|gif|bmp))[^\]]*\]\]|!\[[^\]]*\]\(<?([^)>]+?\.(?:png|jpe?g|webp|gif|bmp))>?\)", re.IGNORECASE)
_ADDRESS = re.compile(r"https?://[^\s<>\"]+", re.IGNORECASE)
_READ = (".md", ".canvas")
_RELATIVE = re.compile(r"\[\[\.\.?/|\]\(<?(?![a-z][a-z0-9+.-]*:|#)[^)\s]*/", re.IGNORECASE)


def address(text: str) -> str:
    """The first web address in a thought, without the full stop or bracket behind it."""
    found = _ADDRESS.search(text)
    return found[0].rstrip(".,;:!?\u00bb\u201d'") .removesuffix(")" if found and "(" not in found[0] else "\0") if found else ""


def beside(text: str) -> str:
    """What he wrote beside the address."""
    page = address(text)
    left = re.sub(r"\(\s*\)|\[\s*\]|<\s*>", " ", text.replace(page, " ")) if page else text
    return re.sub(r"\s+([.,;:])", r"\1", " ".join(left.split())).strip(" .,;:") if page else " ".join(left.split())


def kind(thought: Any) -> str:
    text = thought.text.strip()
    if thought.private:
        return "private"
    if beside(text).endswith(("?", "\uff1f")):
        return "question"
    if address(text):
        return "link"
    return "word" if len(text.split()) <= 2 and len(text) <= 40 else "remark"


def begins(text: str, title: str) -> tuple[list[str], int]:
    """How a note reads without its markup: the first lines, and how many words it has."""
    text = re.sub(r"\A---\r?\n.*?\n---[ \t]*(?:\r?\n|\Z)", "", text, count=1, flags=re.S)
    text = re.sub(r"<!--.*?-->|%%.*?%%", "", text, flags=re.S)
    text = re.sub(r"!\[\[[^\]]*\]\]|!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]+)\]\]|\[([^\]]*)\]\([^)]*\)", lambda m: m[1] or m[2] or "", text)
    lines = [" ".join(re.sub(r"\A(?:[#>*+\-]+[ \t]+|\d+[.)][ \t]+|\[[ xX]\][ \t]+|[ \t]+)+|\*\*|==|`|\A[-*_=|: \t]+\Z", "", line).split()) for line in text.splitlines()]
    lines = [line for line in lines if line]
    if lines and lines[0].casefold() == title.casefold():
        lines = lines[1:]
    return [line[:LOOK_WIDTH] for line in lines[:LOOK_LINES]], sum(len(line.split()) for line in lines)


def _site(page: str) -> str:
    try:
        return (urlsplit(page).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


class Attic:
    def __init__(self, store: Any, state: Any, add_plans: Any) -> None:
        self.store, self.state, self.add_plans, self.vault = store, state, add_plans, store.vault
        self.path = state.folder / "attic.json"

    def _state(self) -> dict[str, Any]:
        value = read_json(self.path)
        return {"left": value.get("left", {}), "desk_day": value.get("desk_day", ""), "undo": value.get("undo")}

    def _change(self, **changes: Any) -> None:
        with locked(self.path.with_suffix(".lock")):
            write_state(self.path, {**self._state(), **changes})

    def _rested(self, key: str, left: dict[str, str]) -> bool:
        return left.get(key, "") <= (date.today() - timedelta(days=REST_DAYS)).isoformat()

    # --- What is there -------------------------------------------------------------------------------------------------

    def _desk(self) -> Path:
        return self.vault / settings.ROOMS["desk"]

    def papers(self) -> list[Path]:
        """The notes on the Desk, those untouched longest first."""
        desk, found = self._desk(), []
        for folder, folders, names in os.walk(desk):
            folders[:] = [name for name in folders if not name.startswith(".")]
            found += [Path(folder, name) for name in names if name.endswith(".md") and not name.startswith(".")]
        return sorted((p for p in found if p.is_file() and not p.is_symlink()), key=lambda p: (p.stat().st_mtime, p.name))

    def shelves(self) -> list[str]:
        library = self.vault / settings.ROOMS["library"]
        return sorted((p.name for p in library.iterdir() if p.is_dir() and not p.name.startswith(".")), key=str.casefold) if library.is_dir() else []

    def view(self, *, box: bool = False, papers: Any = None) -> dict[str, Any]:
        """Every thought with its corner. What is private is only counted, without a word of it, until he turns the key.
        `papers`: those of the round under way, by path; the ones that are no longer on the Desk are left out."""
        store, marks, own = self.store, self.store.marks(), self._state()
        thoughts, unread = store.read()
        rows, corners = [], {name: [] for name in KINDS}
        for thought, row in zip(thoughts, store.rows(self.state, thoughts), strict=True):
            where = kind(thought)
            shut = where == "private" and not box
            settled = thought.id in marks["settled"] or row["state"] == "added"
            page = "" if thought.private else address(thought.text)
            entry = {"id": thought.id, "kind": where, "settled": settled, "at": row["at"], "hour": thought.at.hour, "from": row["from"],
                     "when": row["when"], "state": row["state"], "text": "" if shut else thought.text, "lead": row["lead"], "why": row["why"],
                     "words": "" if shut else beside(thought.text), "title": store.title(thought.id) if page else "", "address": page,
                     "site": _site(page)}
            rows.append(entry)
            if not settled and self._rested(thought.id, own["left"]):
                corners[where].append(entry)
        # One thing for each corner: first what has an answer waiting, then what has waited longest.
        pick = [min(found, key=lambda r: (not r["lead"], r["at"]))["id"] for found in corners.values() if found]
        if isinstance(papers, list):
            offered = [p for p in self.papers() if str(p.relative_to(self.vault)) in papers]
        elif own["desk_day"] <= (date.today() - timedelta(days=DESK_DAYS)).isoformat():
            offered = [p for p in self.papers() if self._rested(str(p.relative_to(self.vault)), own["left"])][:MAX_PAPERS]
        else:
            offered = []
        return {"version": 1, "ok": True, "rows": rows[:MAX_ROWS], "more": max(0, len(rows) - MAX_ROWS), "unread": unread, "round": pick,
                "papers": [self._paper(p) for p in offered], "shelves": self.shelves(), "undo": bool(own["undo"])}

    def _paper(self, path: Path) -> dict[str, Any]:
        """With how it begins, or its picture: a name alone often says nothing any more."""
        changed = datetime.fromtimestamp(path.stat().st_mtime)
        days = (date.today() - changed.date()).days
        since = "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago" if days < 60 else changed.strftime("%B %Y")
        with path.open("rb") as file:
            text = file.read(MAX_LOOK).decode("utf-8", "replace")
        lines, words = begins(text, path.stem)
        shown = _PICTURE.search(text)
        return {"path": str(path.relative_to(self.vault)), "title": path.stem, "days": days, "since": since, "lines": lines, "words": words,
                "whole": path.stat().st_size <= MAX_LOOK, "picture": self._picture(unquote(shown[1] or shown[2])) if shown else ""}

    def _picture(self, name: str) -> str:
        """Where a picture lies that a note names, by its name alone, as Obsidian finds it. Never one outside the vault."""
        wanted = name.replace("\\", "/").rsplit("/", 1)[-1].casefold()
        for folder, folders, names in os.walk(self.vault):
            folders[:] = [each for each in folders if not each.startswith(".")]
            for each in names:
                if each.casefold() == wanted and not Path(folder, each).is_symlink():
                    return str(Path(folder, each))
        return ""

    # --- What he decides ----------------------------------------------------------------------------------------------

    def decide(self, asked: dict[str, Any]) -> str:
        what, id = asked.get("what"), str(asked.get("id", ""))
        if what in ("settle", "keep", "leave", "plan"):
            thought = next((t for t in self.store.thoughts() if t.id == id), None)
            if not thought:
                raise Told("That thought is already gone.")
            return {"settle": self._settle, "keep": self._keep, "leave": self._leave, "plan": self._plan}[what](thought)
        if what == "desk-done":
            self._change(desk_day=date.today().isoformat())  # the last decision can still be taken back
            return ""
        path = self._on_desk(id)
        if what == "paper-stays":
            return self._leave_key(id, "It stays on the Desk.")
        if asked.get("opened") is True:  # in Obsidian, during this round
            time.sleep(OBSIDIAN_SAVES)
        if what == "paper-shelf" and asked.get("shelf") in self.shelves():
            return self._shelve(path, asked["shelf"])
        if what == "paper-go":
            return self._trash(path)
        raise Told("I didn\u2019t understand that. Nothing was changed.")

    def _marked(self, thought: Any) -> list[str]:
        """Settled means that he saw the answer too, and that it is no plan: the lists in CAUGHT and on the phone go by that."""
        answer, marks = self.store.answer(thought.id) or {}, self.store.marks()
        new = [k for k in ("settled", *(() if thought.private else ("read",)), *(("thought",) if answer.get("plan") else ())) if thought.id not in marks[k]]
        for name in new:
            self.store.mark(thought.id, name)
        return new

    def _settle(self, thought: Any) -> str:
        self._change(undo={"what": "settled", "id": thought.id, "marks": self._marked(thought)})
        return "Out of its corner. The case still finds it."

    def _leave_key(self, key: str, said: str) -> str:
        left = {k: day for k, day in self._state()["left"].items() if not self._rested(k, {k: day})}  # what has rested is forgotten
        self._change(left={**left, key: date.today().isoformat()}, undo={"what": "left", "id": key})
        return said

    def _leave(self, thought: Any) -> str:
        return self._leave_key(thought.id, "It stays where it is.")

    def _keep(self, thought: Any) -> str:
        """A new note on the Desk, in his words, with the answer below."""
        if thought.private:
            raise Told("A private thought stays in its box.")
        answer = self.store.answer(thought.id) or {"lead": "", "why": ""}
        title = self.store.title(thought.id)
        name = clean_title(beside(thought.text) or title or _site(address(thought.text))) or "Caught"
        path = self._desk() / f"{name}.md"
        for n in range(2, 100):
            if not path.exists():
                break
            path = self._desk() / f"{name} {n}.md"
        said = "\n>\n> ".join(" ".join(part.split("\n")) for part in (answer["lead"], *answer["why"].split("\n\n")) if part.strip())
        day = f"{thought.at.day} {thought.at.strftime('%B %Y')}"
        text = thought.text.strip() + "\n" + (f"\n{title}\n" if title else "") + (f"\n> {said}\n" if said else "") + f"\nCaught on {day}.\n"
        ensure_inside(self.vault, path)
        replace_file(path, text)
        self._change(undo={"what": "kept", "id": thought.id, "marks": self._marked(thought), "note": str(path.relative_to(self.vault)), "text": text})
        return f"On the Desk: \u201c{path.stem}\u201d."

    def _plan(self, thought: Any) -> str:
        """A task on the day his words named, else without a day, among the loose ends."""
        if thought.private:
            raise Told("A private thought stays in its box.")
        plan = (self.store.answer(thought.id) or {}).get("plan") or {}
        day, time = plan.get("day") or "", (plan.get("time") or "").replace(":", "")
        when = (day + (f"T{time}" if time else "")) if day >= date.today().isoformat() else "someday"
        asked = f"plan.{when}"
        self.store.mark(thought.id, asked)
        self.add_plans(self.store, self.state)
        if self.store.record(thought.id).get("state") == "exists":  # the title is taken: this one gets its date
            asked += ".new"
            self.store.mark(thought.id, asked)
            self.add_plans(self.store, self.state)
        record = self.store.record(thought.id)
        if record.get("state") != "added":
            raise Told("That couldn\u2019t become a task.")
        note = resolve_note(self.vault, record["note"])
        self._change(undo={"what": "planned", "id": thought.id, "marks": [f"plan.{when}", f"plan.{when}.new"], "note": record["note"],
                           "text": read_note(note) if note else ""})
        return f"\u201c{record['title']}\u201d is " + (f"in your plan for {day}." if when != "someday" else "among your loose ends.")

    def _on_desk(self, relative: str) -> Path:
        path = next((p for p in self.papers() if str(p.relative_to(self.vault)) == relative), None)
        if not path:
            raise Told("That paper is no longer on the Desk.")
        return path

    def _shelve(self, path: Path, shelf: str) -> str:
        there = self.vault / settings.ROOMS["library"] / shelf / path.name
        if there.exists():
            raise Told(f"There is already a \u201c{path.stem}\u201d there.")
        # Obsidian finds a note by its name alone. Only a link that names the folder, or a name two notes share, would break.
        if self._tied(path):
            raise Told("Other notes link to where it lies. Move it in the house: Obsidian changes the links.")
        os.rename(path, there)
        self._change(undo={"what": "moved", "from": str(path.relative_to(self.vault)), "to": str(there.relative_to(self.vault))})
        return f"\u201c{path.stem}\u201d now stands in {shelf}."

    def _tied(self, path: Path) -> bool:
        if path.stat().st_size > MAX_NOTE or _RELATIVE.search(path.read_text(encoding="utf-8", errors="replace")):
            return True  # its own links start from where it lies
        inside = str(path.relative_to(self.vault).with_suffix(""))
        by_place = re.compile("|".join(re.escape(p) for p in (inside, quote(inside))), re.IGNORECASE)
        named = re.compile(rf"\[\[{re.escape(path.stem)}(?=[\]|#^])|\]\(<?{re.escape(quote(path.stem))}\.md", re.IGNORECASE)
        twins, links = 0, False
        for folder, folders, names in os.walk(self.vault):
            folders[:] = [name for name in folders if not name.startswith(".")]
            for name in names:
                file = Path(folder, name)
                twins += name.casefold() == path.name.casefold()
                if name.endswith(_READ) and file.stat().st_size <= MAX_NOTE:
                    text = file.read_text(encoding="utf-8", errors="replace")
                    if by_place.search(text):
                        return True
                    links = links or bool(named.search(text))
        return links and twins > 1

    def _trash(self, path: Path) -> str:
        """Obsidian\u2019s own trash in the vault, which it can restore from."""
        trash = self.vault / ".trash"
        trash.mkdir(exist_ok=True)
        there = trash / path.name
        for n in range(2, 1000):
            if not there.exists():
                break
            there = trash / f"{path.stem} {n}{path.suffix}"
        os.rename(path, there)
        self._change(undo={"what": "moved", "from": str(path.relative_to(self.vault)), "to": str(there.relative_to(self.vault))})
        return f"\u201c{path.stem}\u201d is in the trash."

    def undo(self) -> str:
        last = self._state()["undo"]
        if not last:
            raise Told("There is nothing to take back.")
        if last["what"] == "moved":
            now, before = self.vault / last["to"], self.vault / last["from"]
            if not now.is_file() or before.exists():
                raise Told("It has been moved since, so I left it alone.")
            before.parent.mkdir(parents=True, exist_ok=True)
            os.rename(now, before)
        elif last["what"] == "left":
            self._change(left={k: day for k, day in self._state()["left"].items() if k != last["id"]})
        else:
            if last["what"] in ("kept", "planned"):
                note = self.vault / last["note"]
                if note.is_file() and read_note(note) != last["text"]:
                    raise Told("You have changed that note since, so it stays.")
                note.unlink(missing_ok=True)
            if last["what"] == "planned":
                (self.store.root / "plans" / f"{last['id']}.json").unlink(missing_ok=True)
            for name in last["marks"]:
                self.store.unmark(last["id"], name)
        self._change(undo=None)
        name = Path(last["from"] if last["what"] == "moved" else last.get("note", "")).stem
        return f"Taken back: \u201c{name}\u201d." if name else "Taken back. It lies in its corner again."

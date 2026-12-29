"""Suggestions for a day, and the other questions the panel asks a model.

    draft    a few suggestions from ChatGPT for today, late in the evening for tomorrow; nothing is saved
    smaller  one smaller step from ChatGPT for the started task
    prepare  something to say from ChatGPT for a speaking task; saved in private state, not in the vault
    talk     one answer from ChatGPT or Claude in the conversation about goals, with changes to choose from (talk.py, ADR 0020)
    accept   writes the changes the user accepted there; `take-back` undoes one of them
    speak    records what he says for a prepared exercise, writes it down here, and asks ChatGPT for one correction if he allowed
             that (aloud.py, ADR 0026); it ends with standard input. `ear`, `play` and `drop` are about that too
    link     remembers which projects a goal has, or that a heading is not a goal

Only `accept` and `take-back` change notes; a suggestion he takes is a change like any other (change.py). All but `prepare`
and `link` read JSON on standard input. Every command prints one JSON line.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Mapping
from zoneinfo import ZoneInfo

from . import aloud, goals, home, prepare, settings, stuck, talk, tasks
from .daybook import State, ask, read_whole, without_labels
from .files import Refused, Told, one_line
from .model import COUNCIL, Question, problem
from .settings import FIRST, LAST, LATE, STEP, THINGS, UNKNOWN_LENGTH

SHORTEST, LONGEST = 5, 240  # what a model may suggest
MAX_ASKED = 40  # loose ends a model is told of
BROKEN = "Something went wrong with your notes."

INSTRUCTIONS = COUNCIL + """
You draft one day for them. They see your suggestions above their own list of tasks, and take or refuse each one.

Give three fields:
- say: one or two short sentences to them about this draft, at most 160 characters. When they told you something, \
answer that first.
- suggestions: the whole new list of suggestions, no more than there is room for. None is a good answer when the day is full, late or \
they need rest. Fewer and smaller is better than more.
- finished: the labels of things they tell you are already done or bought, from any list below. Only what their words say. \
Each gets a button that they press themselves, so say "press DONE beside it", never that you marked it and never that it cannot be done here. Labels are only for \
the fields that ask for them. They do not see them, so call a thing by its name.

Each suggestion:
- ref: the label of a loose end or one of your current suggestions, like "L2" or "S1". Empty for \
a new action. To keep a current suggestion, repeat it with its label.
- title: for a new action, a concrete action in a few words, in the language of the goals note. Empty when ref is given.
- project: for a new action, one of the listed projects if it belongs to one, else empty.
- at: the start, "HH:MM", within the allowed hours, not overlapping anything already in the day.
- minutes: a realistic length from 5 to 240. Use the length given in the list when there is one.
- why: one short sentence, at most 140 characters: why this, why today. Use only facts given to you.

Prefer finishing a loose end that serves a goal, then a goal that has been quiet, then something small and useful. Do \
not suggest what they just left out, what is already in the day, or a new action that repeats a listed one. Never \
suggest changing what they planned themselves. Leave room between things. If they say how much time they have, \
everything in the day together must fit in it. For another name, another day than this one or a change to a goal, tell them to say it in the conversation \
about their goals (g).

An unfinished task is not a failure: never blame, count missed days or push. Do not invent appointments, places, \
opening hours, deadlines or progress. Write to them in the language of what they told you, else the language of the \
goals note. Plain text only. Do not use tools.
"""
_TEXT = {"type": "string"}
_SUGGESTION = {"ref": _TEXT, "title": _TEXT, "project": _TEXT, "at": _TEXT, "minutes": {"type": "integer"}, "why": _TEXT}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["say", "finished", "suggestions"], "properties": {
    "say": _TEXT, "finished": {"type": "array", "items": _TEXT}, "suggestions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": list(_SUGGESTION), "properties": _SUGGESTION}}}}


QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=120, nothing="No suggestions came back. You can ask again.",
                    instead="Your list works without it.")


def _minutes(text: Any) -> int | None:
    match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", text) if isinstance(text, str) else None
    return int(match[1]) * 60 + int(match[2]) if match else None


def _clock(minutes: int) -> str:
    return f"{minutes // 60:02}:{minutes % 60:02}"


def _length(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 1440 else None


# --- The day as it is ------------------------------------------------------------

def read_plan(vault: Path, asked: dict[str, Any], *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """The day the suggestions are for, as the notes have it now. `asked`: what he said, the suggestions he has (`drafted`)
    and those he refused (`left_out`)."""
    minute = now.hour * 60 + now.minute
    day, zone = now.date() + timedelta(days=minute >= LATE), now.tzinfo
    snapshot = read_whole(vault, now, home_dir)
    projects, links, stand = tasks.projects_in_use(snapshot["tasks"]), goals.load_links(home_dir), []
    for goal in goals.own_goals(goals.read_goals_note(vault)[0] or "", links):
        last = tasks.last_completion(snapshot["tasks"], goals.goal_projects(goal.name, links), now.date())
        stand.append({"name": goal.name, "projects": goals.shown_projects(goal.name, links, projects),
                      "days": (now.date() - last).days if last else None})
    by_row = {tasks.row_id(t): t for t in snapshot["tasks"]}
    own = [{"id": r["id"], "title": r["title"], "project": r["project"], "at": "" if r["time"] == "—" else r["time"], "dur": r["estimate"],
            "fixed": r["id"] not in by_row or bool(by_row[r["id"]].get("recurrence"))}
           for r in tasks.today_rows(snapshot, zone, day) if r["status"] != "done"]
    loose = [{"id": r["id"], "title": r["title"], "project": r["project"], "since": r["carried_from"], "dur": tasks.estimate(by_row[r["id"]]),
              "due": (by_row[r["id"]].get("due") or "")[:10]}
             for r in tasks.loose_rows(snapshot, zone, day) if not by_row[r["id"]].get("recurrence")]
    known = {r["id"] for r in loose}
    drafted = [s for s in asked.get("drafted") or [] if s["id"] in known or s["id"].startswith("new:")]
    return {"day": day.isoformat(), "tomorrow": day > now.date(), "now": minute, "own": own, "drafted": drafted, "loose": loose,
            "goals": stand, "projects": projects, "words": one_line(asked.get("words"), 1000),
            "left_out": [str(s["id"]) for s in asked.get("left_out") or []],
            "left_out_titles": [one_line(s["title"], 200) for s in asked.get("left_out") or []]}


# --- Drafting --------------------------------------------------------------------

def _earliest(plan: dict[str, Any]) -> int:
    return FIRST if plan["tomorrow"] else max(FIRST, -(-plan["now"] // STEP) * STEP)


def _choices(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """What the model may pick, by label. The user's own things and what was just left out are not offered."""
    taken = {i["id"] for i in plan["own"] + plan["drafted"]} | set(plan["left_out"])
    groups = {"S": plan["drafted"], "L": [r for r in plan["loose"] if r["id"] not in taken][:MAX_ASKED]}
    return {f"{letter}{number}": row for letter, rows in groups.items() for number, row in enumerate(rows, 1)}


def _own(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {f"T{number}": item for number, item in enumerate(plan["own"], 1)}


def _room(plan: dict[str, Any]) -> int:
    """How many things still fit a day that should hold a few."""
    return max(0, THINGS - sum(not i["fixed"] for i in plan["own"]))


def build_prompt(plan: dict[str, Any], goals_note: str | None) -> str:
    day = date.fromisoformat(plan["day"])
    lines = [f"The day: {day.strftime('%A %-d %B %Y')} ({'tomorrow' if plan['tomorrow'] else 'today'})."]
    if not plan["tomorrow"]:
        lines.append(f"It is {_clock(plan['now'])} now.")
    lines += [f"Allowed start times: {_clock(_earliest(plan))} to {_clock(LAST)}.",
              f"Room for suggestions: {_room(plan)}.",
              "", "## Their goals note", (goals_note or "(none yet)").strip(), "", "## Goals and last finished task"]
    lines += [f"- {g['name']} | projects: {', '.join(g['projects']) or 'none linked'} | " +
              ("nothing finished yet" if g["days"] is None else "today" if g["days"] == 0 else f"{g['days']} days ago")
              for g in plan["goals"]] or ["(none)"]
    lines += ["", "## Projects", ", ".join(plan["projects"]) or "(none)", "", "## Already in the day, theirs"]
    lines += [f"- {label} | {i['at'] or 'no time'} | {i['title']} | {i['dur'] or 'unknown'} min" for label, i in _own(plan).items()] or ["(nothing)"]
    lines += ["", "## Loose ends"]
    lines += [f"- {label} | {row['title']} | project: {row.get('project') or '-'} | {row.get('dur') or 'unknown'} min"
              + (f" | unfinished since {row['since']}" if row.get("since") else "")
              + (f" | due {row['due']}" if row.get("due") else "")
              for label, row in _choices(plan).items() if label[0] != "S"] or ["(none)"]
    drafted = {label: i for label, i in _choices(plan).items() if label[0] == "S"}
    if drafted:
        lines += ["", "## Your current suggestions"]
        lines += [f"- {label} | {i['at']} | {i['title']} | {i['dur']} min" for label, i in drafted.items()]
    if plan["left_out_titles"]:
        lines += ["", "## They left these out just now", *(f"- {t}" for t in plan["left_out_titles"])]
    if plan["words"]:
        lines += ["", "## They tell you", plan["words"]]
    return "\n".join(lines)


def _free(start: int, length: int, busy: list[tuple[int, int]]) -> bool:
    return all(start + length <= a or start >= b for a, b in busy)


def check_draft(raw: Any, plan: dict[str, Any]) -> dict[str, Any]:
    """Only suggestions that fit the day are shown; the rest are dropped without a trace in the tasks."""
    if not isinstance(raw, dict) or not isinstance(raw.get("say"), str) or not isinstance(raw.get("suggestions"), list):
        raise Refused("model_invalid_output")
    choices, used = _choices(plan), set()
    titles = {r["title"].casefold() for r in plan["own"] + plan["loose"]}
    busy = [(_minutes(i["at"]), _minutes(i["at"]) + (i["dur"] or UNKNOWN_LENGTH)) for i in plan["own"] if i["at"]]
    result, dropped = [], 0
    for item in raw["suggestions"][:_room(plan)]:
        dropped += 1  # until it passes
        if not isinstance(item, dict):
            continue
        at, length, why = _minutes(item.get("at")), _length(item.get("minutes")), item.get("why")
        title = tasks.clean_title(item.get("title"))
        if item.get("ref"):
            source = choices.get(item["ref"])
        elif title and title.casefold() not in titles:
            project = item.get("project") if item.get("project") in plan["projects"] else None
            source = {"id": "new:" + title, "title": title, "project": project}
        else:
            source = None
        if source is None or source["id"] in used or at is None or length is None or not SHORTEST <= length <= LONGEST:
            continue
        if not isinstance(why, str) or not _earliest(plan) <= at <= LAST or not _free(at, length, busy):
            continue
        dropped -= 1
        used.add(source["id"])
        busy.append((at, at + length))
        result.append({"id": source["id"], "title": source["title"], "project": source.get("project"),
                       "at": _clock(at), "dur": length, "why": one_line(why, 200)})
    known = {**choices, **_own(plan)}
    over = [known[label]["id"] for label in raw.get("finished") or [] if isinstance(label, str) and label in known]
    over = [id for id in dict.fromkeys(over) if id.startswith("task:") and not any(i["id"] == id and i["fixed"] for i in plan["own"])]
    result = [r for r in result if r["id"] not in over]
    say = one_line(without_labels(raw["say"], {label: row["title"] for label, row in known.items()}), 400)
    if dropped and not over:
        say = "This is what fits." if result else "Nothing I thought of fits this day. That’s fine."
    return {"ok": True, "day": plan["day"], "tomorrow": plan["tomorrow"], "say": say, "finished": over, "suggestions": sorted(result, key=lambda i: i["at"])}


def draft(vault: Path, asked: dict[str, Any], model: Any, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    plan = read_plan(vault, asked, now=now, home_dir=home_dir)
    return ask(QUESTION, build_prompt(plan, goals.read_goals_note(vault)[0]), lambda raw: check_draft(raw, plan), model, state)


# --- Command line ----------------------------------------------------------------


def smaller(asked: Any, model: Any, state: State) -> dict[str, Any]:
    """One smaller step for the started task, only when the user asked (change 0024). Reads no notes."""
    return {"ok": True, "step": ask(stuck.QUESTION, stuck.build_prompt(asked), stuck.check, model, state)}


def _exercise_prompt(vault: Path, task: Mapping[str, Any], name: str, known: Mapping[str, Any], home_dir: Path) -> str:
    note, links = goals.read_goals_note(vault)[0] or "", goals.load_links(home_dir)
    mine = [g.name for g in goals.own_goals(note, links) if tasks.names_of(task) & goals.goal_projects(g.name, links)]
    return prepare.build_prompt(task["title"], name, goals.goal_text(note, mine), known)


def prepare_for_phone(vault: Path, model: Any, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    """One more thing to say away from the laptop, when there are too few (ADR 0027). `made`: False when nothing is wanted."""
    def read() -> dict[str, Any]:
        return {tasks.row_id(t): t for t in read_whole(vault, now, home_dir)["tasks"] if tasks.is_open(t)}

    everything, known = read(), prepare.load(home_dir)
    row_id = prepare.phone_wants(known, everything)
    if row_id is None:
        return {"ok": True, "made": False}
    task = everything[row_id]
    found = ask(prepare.QUESTION, _exercise_prompt(vault, task, prepare.language(tasks.projects_of(task)), known, home_dir), prepare.check, model, state)
    return {"ok": True, "made": prepare.about(read().get(row_id)) == prepare.about(task) and prepare.store_for_phone(home_dir, row_id, task, found)}


def prepare_task(vault: Path, row_id: str, model: Any, state: State, *, now: datetime, home_dir: Path,
                 once: bool = False, another: bool = False) -> dict[str, Any]:
    """Something to say for one task. Only for a language the user said yes to, or `once`, when he asked to see one."""
    def read() -> dict[str, Any] | None:
        return next((t for t in read_whole(vault, now, home_dir)["tasks"] if tasks.row_id(t) == row_id and tasks.is_open(t)), None)

    task, known = read(), prepare.load(home_dir)
    name = prepare.language(tasks.projects_of(task))
    if name is None or not (once or known["allowed"].get(name) is True):
        raise Told(home.STALE)
    if (ready := prepare.ready(known, task)) and not another:
        return {"ok": True, "fits": ready["fits"]}
    prompt = _exercise_prompt(vault, task, name, known, home_dir)
    key = prepare.begin(home_dir, row_id, name, once=once)
    if key is None:
        raise Told(home.STALE)
    try:
        found = ask(prepare.QUESTION, prompt, prepare.check, model, state)
        # Meanwhile he may have said no or asked again (the key), and the task may be over or another one.
        if prepare.about(read()) == prepare.about(task) and prepare.store(home_dir, row_id, key, task, found):
            return {"ok": True, "fits": found["fits"]}
        return {"ok": True, "fits": False, "late": True}
    finally:
        prepare.end(home_dir, row_id, key)


def speak(row_id: str, key: str, state: State, *, now: datetime, home_dir: Path) -> dict[str, Any]:
    exercise = prepare.load(home_dir)["ready"].get(row_id)
    if not exercise or exercise["key"] != key:
        raise Told(home.STALE)
    return aloud.speak(settings.state_dir("aloud"), exercise, now, aloud.tell, lambda prompt, check: ask(aloud.QUESTION, prompt, check, aloud.QUESTION.model(), state))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-day", description="Ask for suggestions, a smaller step or a conversation")
    parser.add_argument("--vault", type=Path, default=settings.VAULT)
    parser.add_argument("--timezone", default=settings.local_zone_name(), help="IANA zone (default: system)")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("draft", "smaller", "talk", "accept", "take-back", "prepare-for-phone"):
        commands.add_parser(name)
    ahead = commands.add_parser("prepare")
    ahead.add_argument("row_id")
    ahead.add_argument("--once", action="store_true", help="the user asked to see one before deciding")
    ahead.add_argument("--another", action="store_true", help="replace what is ready")
    exercise = commands.add_parser("speak")
    exercise.add_argument("row_id")
    exercise.add_argument("key")
    commands.add_parser("ear").add_argument("answer", choices=("yes", "no"), help="may the text of what he says be corrected by ChatGPT?")
    for name in ("play", "drop"):
        commands.add_parser(name).add_argument("recording")
    link = commands.add_parser("link")
    link.add_argument("goal")
    link.add_argument("projects", nargs="*", help="left out: this goal has no project")
    link.add_argument("--not-a-goal", action="store_true")
    args = parser.parse_args(argv)
    vault, home_dir, state = args.vault.expanduser(), settings.state_dir("home"), State(settings.state_dir("day"))
    now = datetime.fromtimestamp(time.time(), ZoneInfo(args.timezone))
    here = {"now": now, "home_dir": home_dir}

    def said() -> dict[str, Any]:
        return json.loads(sys.stdin.read(256 * 1024))

    def talked() -> dict[str, Any]:
        asked = said()
        return talk.answer(vault, asked, talk.QUESTION.model(asked["who"]), state, **here)

    run: dict[str, Callable[[], dict[str, Any] | None]] = {
        "draft": lambda: draft(vault, said(), QUESTION.model(), state, **here),
        "smaller": lambda: smaller(said(), stuck.QUESTION.model(), state),
        "prepare": lambda: prepare_task(vault, args.row_id, prepare.QUESTION.model(), state, once=args.once, another=args.another, **here),
        "prepare-for-phone": lambda: prepare_for_phone(vault, prepare.QUESTION.model(), state, **here),
        "speak": lambda: speak(args.row_id, args.key, state, **here),
        "ear": lambda: aloud.allow(settings.state_dir("aloud"), args.answer == "yes"),
        "play": lambda: aloud.play(settings.state_dir("aloud"), args.recording),
        "drop": lambda: aloud.recording(settings.state_dir("aloud"), args.recording).unlink(),
        "talk": talked,
        "accept": lambda: talk.accept(vault, said(), state, **here),
        "take-back": lambda: talk.take_back(vault, said(), state, home_dir=home_dir),
        "link": lambda: goals.save_link(home_dir, args.goal, None if args.not_a_goal else args.projects),
    }
    try:
        if not vault.is_dir():
            raise Told("Couldn’t find your notes folder.")
        result = run[args.command]() or {"ok": True}
    except Told as error:
        result = {"ok": False, "error": str(error)}
    except Refused as error:  # before the question: the tool that asks is missing, or the notes folder is set up oddly
        print(f"perseverance-day: {error.code}", file=sys.stderr)
        result = {"ok": False, "error": problem(error.code) or BROKEN}
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"perseverance-day: {type(error).__name__}", file=sys.stderr)  # its text could name a file
        result = {"ok": False, "error": BROKEN}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

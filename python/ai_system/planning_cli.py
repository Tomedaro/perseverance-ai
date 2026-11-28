"""Interactive planning conversation: `perseverance-plan`.

The model proposes; this program shows each proposal and changes the vault only
after the user accepts it here.
"""
from __future__ import annotations

import argparse
import difflib
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from .activitywatch_observation import ActivityWatchPolicy
from .declared_intent_cli import build_tasknotes_situation
from .planning import (
    MODES,
    CodexModel,
    ModelChoice,
    PlanningModel,
    PlanningUnavailable,
    Proposal,
    append_log,
    build_prompt,
    choose_mode,
    create_task,
    list_models,
    local_zone_name,
    read_goals_note,
    session_log_path,
    situation_summary,
    validate_proposal,
    write_goals_note,
)
from .tasknotes_reader import read_tasknotes_snapshot

DEFAULT_VAULT = Path.home() / "Sync" / "Perseverance.Gu"


@dataclass
class PlanningSession:
    vault: Path
    model: PlanningModel
    timezone_name: str
    mode: str | None = None
    activitywatch: ActivityWatchPolicy | None = None
    log_path: Path | None = None
    clock: Callable[[], float] = time.time
    history: list[dict[str, str]] = field(default_factory=list)
    goals_hash: str = ""
    on_model_change: Callable[[str | None], None] | None = None

    def now(self) -> datetime:
        return datetime.fromtimestamp(self.clock(), ZoneInfo(self.timezone_name))

    def _log(self, record: dict[str, Any]) -> None:
        if self.log_path is not None:
            append_log(self.log_path, {"at": self.now().isoformat(timespec="seconds"), **record})

    def turn(self, user_text: str | None) -> Proposal:
        """Send one turn; returns a validated proposal. Raises PlanningUnavailable."""
        now = self.now()
        epoch = int(self.clock())
        goals, self.goals_hash = read_goals_note(self.vault)
        snapshot = read_tasknotes_snapshot(self.vault, as_of_epoch=epoch, timezone_name=self.timezone_name)
        situation = build_tasknotes_situation(self.vault, as_of_epoch=epoch, timezone_name=self.timezone_name,
                                              activitywatch=self.activitywatch, snapshot=snapshot)
        if self.mode is None:
            self.mode = choose_mode(goals_note=goals, now=now)
        pending = [{"role": "user", "text": user_text}] if user_text else []
        tasks = snapshot.get("tasks") if isinstance(snapshot.get("tasks"), list) else []
        prompt = build_prompt(mode=self.mode, now=now, goals_note=goals, tasks=tasks,
                              tasks_complete=situation["planning_source"]["complete"],
                              situation=situation_summary(situation), history=self.history + pending)
        proposal = validate_proposal(self.model.propose(prompt), today=now.date(),
                                     existing_titles={str(t.get("title", "")) for t in tasks})
        for turn in pending:
            self.history.append(turn)
            self._log(turn)
        self.history.append({"role": "assistant", "text": proposal.reply})
        self._log({"role": "assistant", "text": proposal.reply, "rejected": proposal.rejected,
                   "proposed_goals_note": proposal.goals_note is not None,
                   "proposed_tasks": [t.title for t in proposal.tasks]})
        return proposal

    def apply(self, proposal: Proposal, *, accept_goals: bool, task_numbers: set[int]) -> list[str]:
        """Apply only what the user accepted; returns a human-readable outcome list."""
        outcome: list[str] = []
        if proposal.goals_note is not None:
            if accept_goals:
                try:
                    # Refuse if the note changed after the model saw it.
                    write_goals_note(self.vault, proposal.goals_note, expected_hash=self.goals_hash)
                    outcome.append("accepted goals note")
                except PlanningUnavailable as error:
                    outcome.append(f"could not save goals note: {error.code}")
            else:
                outcome.append("declined goals note")
        created = self.now()
        for number, task in enumerate(proposal.tasks, 1):
            if number not in task_numbers:
                outcome.append(f"declined task: {task.title}")
                continue
            try:
                create_task(self.vault, task, created=created)
                outcome.append(f"created task: {task.title}")
            except PlanningUnavailable as error:
                outcome.append(f"could not create task {task.title}: {error.code}")
        if outcome:
            note = "User decisions: " + "; ".join(outcome)
            self.history.append({"role": "system", "text": note})
            self._log({"role": "system", "text": note})
        return outcome


def parse_selection(answer: str, count: int) -> set[int]:
    answer = answer.strip().lower()
    if answer in ("a", "all", "y", "yes"):
        return set(range(1, count + 1))
    picked = {int(part) for part in answer.replace(",", " ").split() if part.isdigit()}
    return {n for n in picked if 1 <= n <= count}


def present(session: PlanningSession, proposal: Proposal, *, ask: Callable[[str], str],
            show: Callable[[str], None]) -> None:
    show("\n" + proposal.reply + "\n")
    for problem in proposal.rejected:
        show(f"  (ignored invalid suggestion: {problem})")
    accept_goals = False
    if proposal.goals_note is not None:
        current, _ = read_goals_note(session.vault)
        diff = difflib.unified_diff((current or "").splitlines(), proposal.goals_note.splitlines(),
                                    "Goals.md (current)", "Goals.md (proposed)", lineterm="")
        show("Proposed goals note:\n" + "\n".join(diff))
        accept_goals = ask("Save this goals note? [y/N] ").strip().lower() in ("y", "yes")
    numbers: set[int] = set()
    if proposal.tasks:
        show("Proposed tasks:")
        for number, task in enumerate(proposal.tasks, 1):
            when = task.scheduled or "no date"
            est = f", {task.time_estimate} min" if task.time_estimate else ""
            project = f" [{task.project}]" if task.project else ""
            show(f"  {number}. {task.title}{project} — {when}{est}\n     {task.why}")
        numbers = parse_selection(ask("Create which? [a]ll, numbers (e.g. 1 3), or Enter for none: "),
                                  len(proposal.tasks))
    if proposal.goals_note is not None or proposal.tasks:
        for line in session.apply(proposal, accept_goals=accept_goals, task_numbers=numbers):
            show("  - " + line)


FATAL = ("model_not_logged_in", "model_tool_missing")
SWITCHABLE = ("model_usage_limit", "model_unavailable")


def pick_model(session: PlanningSession, models: list[ModelChoice], *, ask: Callable[[str], str],
               show: Callable[[str], None], exhausted: set[str | None], retry: bool = False) -> bool:
    """Let the user choose a model; returns False if they decline (retry mode only)."""
    current = session.model.model
    show("\nModels:")
    show(f"  0. Account default{'  (current)' if current is None else ''}"
         f"{'  (limit reached)' if None in exhausted else ''}")
    for number, choice in enumerate(models, 1):
        marks = ("  (current)" if choice.slug == current else "") + \
                ("  (limit reached)" if choice.slug in exhausted else "")
        show(f"  {number}. {choice.name}{marks}" + (f" — {choice.description}" if choice.description else ""))
    prompt = ("Pick another model to retry, or Enter to stop: " if retry
              else "Model number, or Enter to keep current: ")
    try:
        answer = ask(prompt).strip()
    except EOFError:
        return False
    if not answer:
        return not retry
    if not answer.isdigit() or not 0 <= int(answer) <= len(models):
        show("Unknown choice; keeping the current model.")
        return not retry
    slug = None if int(answer) == 0 else models[int(answer) - 1].slug
    session.model = session.model.with_model(slug)
    if session.on_model_change is not None:
        session.on_model_change(slug)
    show(f"Using {next((m.name for m in models if m.slug == slug), 'the account default')}.")
    return True


def run(session: PlanningSession, *, models: list[ModelChoice] = (), ask: Callable[[str], str] = input,
        show: Callable[[str], None] = print) -> int:
    show(f"Perseverance planning ({session.mode or 'auto'} mode). /model switches model, /quit stops.")
    exhausted: set[str | None] = set()
    if models:
        pick_model(session, list(models), ask=ask, show=show, exhausted=exhausted)
    user_text: str | None = None
    while True:
        try:
            proposal = session.turn(user_text)
        except PlanningUnavailable as error:
            if error.code == "model_usage_limit":
                exhausted.add(session.model.model)
                show(f"\nThis model is out of usage{f' ({error.detail})' if error.detail else ''}. Nothing was changed.")
            else:
                show(f"\nThe planning model is unavailable ({error}). Nothing was changed.")
            if error.code in SWITCHABLE:
                if models and pick_model(session, list(models), ask=ask, show=show, exhausted=exhausted,
                                         retry=True):
                    continue  # resend the same message with the new model
                return 3
            if error.code in FATAL:
                return 3
            proposal = None
        if proposal is not None:
            present(session, proposal, ask=ask, show=show)
        while True:
            try:
                line = ask("\n> ").strip()
            except EOFError:
                return 0
            if line in ("/quit", "/q", "/exit"):
                return 0
            if line == "/model":
                if models:
                    pick_model(session, list(models), ask=ask, show=show, exhausted=exhausted)
                else:
                    show("No model list available; start with --model to choose one.")
                continue
            if line:
                user_text = line
                break


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-plan",
                                     description="Plan with Perseverance; proposals change nothing until you accept")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--timezone", default=None, help="IANA zone (default: system)")
    parser.add_argument("--mode", choices=MODES, default=None, help="default: chosen from goals note and time of day")
    parser.add_argument("--model", default=None,
                        help="Codex model slug; skips the model picker (default: pick at start)")
    parser.add_argument("--no-activitywatch", action="store_true")
    args = parser.parse_args(argv)
    return _start(args, parser)


def _start(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    zone_name = args.timezone or local_zone_name()
    try:
        ZoneInfo(zone_name)
    except Exception:
        parser.error(f"unknown timezone {zone_name}")
    memory = session_log_path(datetime.now()).parent / "model"
    remembered = memory.read_text(encoding="utf-8").strip() if memory.is_file() else ""
    try:
        model = CodexModel.from_path(model=args.model or remembered or None)
    except PlanningUnavailable as error:
        print(f"Cannot start planning: {error}", file=sys.stderr)
        return 3
    models = [] if args.model else list_models(model.codex_home)
    if model.model and models and model.model not in {m.slug for m in models}:
        model = model.with_model(None)  # remembered model no longer offered
    session = PlanningSession(vault=args.vault.expanduser(), model=model, timezone_name=zone_name,
                              mode=args.mode,
                              activitywatch=None if args.no_activitywatch else ActivityWatchPolicy(),
                              on_model_change=lambda slug: memory.write_text(slug or "", encoding="utf-8"))
    session.log_path = session_log_path(session.now())
    return run(session, models=models)


if __name__ == "__main__":
    raise SystemExit(main())

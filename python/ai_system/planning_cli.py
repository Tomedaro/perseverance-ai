"""Interactive planning conversation: `perseverance-plan`.

The model proposes; this program shows each proposal and changes the vault only
after the user accepts it here.
"""
from __future__ import annotations

import argparse
import difflib
import os
import shutil
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping
from zoneinfo import ZoneInfo

from .activitywatch_observation import ActivityWatchPolicy
from .declared_intent_cli import build_tasknotes_situation
from .planning import (
    CLAUDE_MODELS,
    GOALS_NOTE,
    MODES,
    ClaudeModel,
    CodexModel,
    ModelChoice,
    PlanningModel,
    PlanningUnavailable,
    Proposal,
    append_log,
    build_prompt,
    choose_mode,
    claude_config_dir,
    create_task,
    list_models,
    local_zone_name,
    read_goals_note,
    session_log_path,
    situation_summary,
    validate_proposal,
    write_goals_note,
)
from .reminders import KINDS, remind
from .tasknotes_reader import read_tasknotes_snapshot
from .today import (
    HINTS,
    DesktopApp,
    Kit,
    Step,
    default_state_dir,
    installed_apps,
    kit_for,
    load_kits,
    resolve_kit,
    save_kit,
)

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
    on_model_change: Callable[[ModelChoice], None] | None = None
    backends: dict[str, PlanningModel] = field(default_factory=dict)
    # Start kits (change 0013): where approved kits live and how installed apps are listed.
    kit_dir: Path | None = None
    apps: Callable[[], Mapping[str, DesktopApp]] = installed_apps
    last_tasks: list[dict[str, Any]] = field(default_factory=list)  # from the latest read, for local display

    def now(self) -> datetime:
        return datetime.fromtimestamp(self.clock(), ZoneInfo(self.timezone_name))

    def _log(self, record: dict[str, Any]) -> None:
        if self.log_path is not None:
            append_log(self.log_path, {"at": self.now().isoformat(timespec="seconds"), **record})

    def turn(self, user_text: str) -> Proposal:
        """Send one user message; returns a validated proposal. Raises PlanningUnavailable."""
        now = self.now()
        epoch = int(self.clock())
        goals, self.goals_hash = read_goals_note(self.vault)
        snapshot = read_tasknotes_snapshot(self.vault, as_of_epoch=epoch, timezone_name=self.timezone_name)
        situation = build_tasknotes_situation(self.vault, as_of_epoch=epoch, timezone_name=self.timezone_name,
                                              activitywatch=self.activitywatch, snapshot=snapshot)
        if self.mode is None:
            self.mode = choose_mode(has_goals=bool(goals), now=now)
        pending = [{"role": "user", "text": user_text}]
        tasks = snapshot.get("tasks") if isinstance(snapshot.get("tasks"), list) else []
        self.last_tasks = tasks
        kits = load_kits(self.kit_dir) if self.kit_dir is not None else {}
        kit_projects = sorted({name for kit in kits.values() for name in kit.projects}, key=str.casefold)
        prompt = build_prompt(mode=self.mode, now=now, goals_note=goals, tasks=tasks,
                              tasks_complete=situation["planning_source"]["complete"],
                              situation=situation_summary(situation), history=self.history + pending,
                              kit_projects=kit_projects)
        proposal = validate_proposal(self.model.propose(prompt), today=now.date(),
                                     existing_titles={str(t.get("title", "")) for t in tasks})
        if proposal.start_kit_request is not None:
            if self.kit_dir is None:
                proposal.rejected.append("start kit: not available here")
            else:
                said = [t["text"] for t in self.history + pending if t["role"] == "user"]
                proposal.start_kit, problems = resolve_kit(proposal.start_kit_request, user_texts=said,
                                                           vault=self.vault, apps=self.apps())
                proposal.rejected.extend(problems)
        for turn in pending:
            self.history.append(turn)
            self._log(turn)
        self.history.append({"role": "assistant", "text": proposal.reply})
        self._log({"role": "assistant", "text": proposal.reply, "rejected": proposal.rejected,
                   "proposed_goals_note": proposal.goals_note is not None,
                   "proposed_tasks": [t.title for t in proposal.tasks],
                   "proposed_start_kit": proposal.start_kit is not None})
        return proposal

    def apply(self, proposal: Proposal, *, accept_goals: bool, task_numbers: set[int],
              accept_kit: bool = False) -> list[str]:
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
        if proposal.start_kit is not None:
            project = proposal.start_kit.projects[0]
            if accept_kit and self.kit_dir is not None:
                old = load_kits(self.kit_dir).get(project.casefold())  # its workspace is chosen on home, not here
                save_kit(self.kit_dir, replace(proposal.start_kit, workspace=old.workspace if old else 0), now=created)
                outcome.append(f"saved Start kit: {project}")
            else:
                outcome.append(f"declined Start kit: {project}")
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


def wrap(text: str, width: int | None = None, *, hang: str = "") -> str:
    """Fill each line to the terminal width at word boundaries, keeping its indentation."""
    width = width or shutil.get_terminal_size((100, 24)).columns
    lines = []
    for line in text.splitlines():
        if not line.strip():
            lines.append("")
            continue
        lead = line[:len(line) - len(line.lstrip())]
        lines.append(textwrap.fill(line.strip(), width, initial_indent=lead, subsequent_indent=lead + hang,
                                   break_long_words=False, break_on_hyphens=False))
    return "\n".join(lines)


def present(session: PlanningSession, proposal: Proposal, *, ask: Callable[[str], str],
            show: Callable[[str], None], width: int | None = None) -> None:
    show("\n" + wrap(proposal.reply, width) + "\n")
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
            show(wrap(f"  {number}. {task.title}{project} — {when}{est}", width, hang="   "))
            show(wrap(f"     {task.why}", width))
        numbers = parse_selection(ask("Create which? [a]ll, numbers (e.g. 1 3), or Enter for none: "),
                                  len(proposal.tasks))
    accept_kit = False
    if proposal.start_kit is not None:
        kit = proposal.start_kit
        show(f"Proposed Start kit for {kit.projects[0]}:")
        for number, step in enumerate(kit.steps, 1):
            show(wrap(f"  {number}. {_describe_step(step)}", width, hang="     "))
        show(wrap(_kit_reach(kit, session.last_tasks), width, hang="  "))
        accept_kit = ask(f"Save this Start kit for {kit.projects[0]}? [y/N] ").strip().lower() in ("y", "yes")
    if proposal.goals_note is not None or proposal.tasks or proposal.start_kit is not None:
        for line in session.apply(proposal, accept_goals=accept_goals, task_numbers=numbers,
                                  accept_kit=accept_kit):
            show(wrap("  - " + line, width, hang="  "))


def _describe_step(step: Step) -> str:
    """Everything Start will touch, in full, so the user approves exactly that."""
    if step.kind == "note":
        return f"Note   {step.target}" + (f" › {step.heading}" if step.heading else "")
    if step.kind == "app":
        return f"App    {step.label} ({step.target})"
    if step.kind == "link":
        return f"Link   {step.target}" + (f" (opens in {step.label}, {step.via})" if step.via else " (default browser)")
    return f"Hint   {HINTS[step.target]}"


def _kit_reach(kit: Kit, tasks: list[dict[str, Any]]) -> str:
    """Which open tasks would get Start, computed locally, so a mismatched project name is visible."""
    project = kit.projects[0]
    kits = {name.casefold(): kit for name in kit.projects}
    live = [t for t in tasks if isinstance(t, dict) and not t.get("archived")]
    reached = [t for t in live if kit_for(t, kits) is not None]
    if reached:
        return f"Start will appear on {len(reached)} task(s) with project {project}."
    names = sorted({p for t in live for p in t.get("projects", []) if isinstance(p, str)}, key=str.casefold)
    used = f" Projects in use: {', '.join(names)}." if names else ""
    return f"No task uses project {project} yet.{used}"


FATAL = ("model_tool_missing",)
SWITCHABLE = ("model_usage_limit", "model_unavailable", "model_not_logged_in")
PROVIDER_NAMES = {"codex": "ChatGPT / Codex", "claude": "Claude"}


def _key(choice: ModelChoice | PlanningModel) -> tuple[str, str | None]:
    return (choice.provider, choice.slug if isinstance(choice, ModelChoice) else choice.model)


def pick_model(session: PlanningSession, models: list[ModelChoice], *, ask: Callable[[str], str],
               show: Callable[[str], None], exhausted: set[tuple[str, str | None]], retry: bool = False) -> bool:
    """Let the user choose a model; returns False if they decline (retry mode only)."""
    current = _key(session.model)
    show("\nModels:")
    provider = None
    for number, choice in enumerate(models, 1):
        if choice.provider != provider:
            provider = choice.provider
            show(f" {PROVIDER_NAMES.get(provider, provider)}")
        marks = ("  (current)" if _key(choice) == current else "") + \
                ("  (limit reached)" if _key(choice) in exhausted else "")
        show(f"  {number}. {choice.name}{marks}" + (f" — {choice.description}" if choice.description else ""))
    prompt = ("Pick another model to retry, or Enter to stop: " if retry
              else "Model number, or Enter to keep current: ")
    try:
        answer = ask(prompt).strip()
    except EOFError:
        return False
    if not answer:
        return not retry
    if not answer.isdigit() or not 1 <= int(answer) <= len(models):
        show("Unknown choice; keeping the current model.")
        return not retry
    choice = models[int(answer) - 1]
    session.model = session.backends[choice.provider].with_model(choice.slug)
    if session.on_model_change is not None:
        session.on_model_change(choice)
    show(f"Using {choice.name}.")
    return True


OPENING = {
    "intake": "What would you like to be able to do a few months from now?",
    "morning": 'What do you want from today? A time budget helps, e.g. "40 minutes around lunch".',
}
DEFAULT_OPENING = "What would you like to plan?"


def model_label(session: PlanningSession, models: list[ModelChoice]) -> str:
    provider, slug = _key(session.model)
    named = next((m for m in models if slug is not None and _key(m) == (provider, slug)), None)
    if named is not None:
        return named.name
    name = PROVIDER_NAMES.get(provider, provider)
    return f"{name} {slug}" if slug else f"{name} (account default)"


def run(session: PlanningSession, *, models: list[ModelChoice] = (), ask: Callable[[str], str] = input,
        show: Callable[[str], None] = print, width: int | None = None) -> int:
    """Wait for the user's request; nothing is read or sent before the first message."""
    models = list(models)
    if session.mode is None:
        # Existence only: the note itself is read with the first message.
        session.mode = choose_mode(has_goals=(session.vault / GOALS_NOTE).is_file(), now=session.now())
    show(f"Perseverance planning · {model_label(session, models)} · /model changes it · /quit leaves")
    show("\n" + wrap(OPENING.get(session.mode, DEFAULT_OPENING), width))
    exhausted: set[tuple[str, str | None]] = set()
    while True:
        try:
            line = ask("\n> ").strip()
        except EOFError:
            return 0
        if line in ("/quit", "/q", "/exit"):
            return 0
        if line == "/model":
            if models:
                pick_model(session, models, ask=ask, show=show, exhausted=exhausted)
            else:
                show("No model list available; start with --model to choose one.")
            continue
        if not line:
            continue
        while True:
            try:
                proposal = session.turn(line)
            except PlanningUnavailable as error:
                if error.code == "model_usage_limit":
                    exhausted.add(_key(session.model))
                    show(f"\nThis model is out of usage{f' ({error.detail})' if error.detail else ''}. "
                         "Nothing was changed.")
                elif error.code == "model_not_logged_in":
                    show(f"\nNot signed in for this model ({error.detail}). Nothing was changed.")
                else:
                    show(f"\nThe planning model is unavailable ({error}). Nothing was changed.")
                if error.code in SWITCHABLE:
                    if models and pick_model(session, models, ask=ask, show=show, exhausted=exhausted,
                                             retry=True):
                        continue  # resend the same message with the new model
                    return 3
                if error.code in FATAL:
                    return 3
                break
            present(session, proposal, ask=ask, show=show, width=width)
            break


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-plan",
                                     description="Plan with Perseverance; proposals change nothing until you accept")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--timezone", default=None, help="IANA zone (default: system)")
    parser.add_argument("--mode", choices=MODES, default=None, help="default: chosen from goals note and time of day")
    parser.add_argument("--model", default=None,
                        help="codex:<slug>, codex:default or claude:<opus|sonnet|haiku>; skips the picker")
    parser.add_argument("--no-activitywatch", action="store_true")
    parser.add_argument("--login-claude", action="store_true",
                        help="Sign in to Claude Code with your Claude subscription, then exit")
    parser.add_argument("--remind", choices=sorted(KINDS), default=None,
                        help="Show the morning/evening reminder if still due (no model call), then exit")
    parser.add_argument("--open", default="perseverance-open",
                        help="Command run when the reminder is clicked")
    args = parser.parse_args(argv)
    if args.login_claude:
        return _login_claude()
    if args.remind:
        zone_name = args.timezone or local_zone_name()
        now = datetime.now(ZoneInfo(zone_name))
        print(remind(args.remind, now=now, log_dir=session_log_path(now).parent, open_command=args.open))
        return 0
    return _start(args, parser)


def _login_claude() -> int:
    config = claude_config_dir()
    config.mkdir(mode=0o700, exist_ok=True)
    try:
        claude = ClaudeModel.from_path().claude
    except PlanningUnavailable as error:
        print(f"Cannot sign in: {error}", file=sys.stderr)
        return 3
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config)}
    return subprocess.run([claude, "auth", "login", "--claudeai"], env=env, check=False).returncode


def _parse_model(value: str) -> tuple[str, str | None]:
    provider, _, slug = value.partition(":")
    if not slug:
        provider, slug = "codex", value
    return provider, None if slug == "default" else slug


def _start(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    zone_name = args.timezone or local_zone_name()
    try:
        ZoneInfo(zone_name)
    except Exception:
        parser.error(f"unknown timezone {zone_name}")
    backends: dict[str, PlanningModel] = {}
    for provider, factory in (("codex", CodexModel.from_path), ("claude", ClaudeModel.from_path)):
        try:
            backends[provider] = factory()
        except PlanningUnavailable:
            pass
    if not backends:
        print("Cannot start planning: neither codex nor claude is available", file=sys.stderr)
        return 3
    models: list[ModelChoice] = []
    if "codex" in backends:
        models += [ModelChoice("codex", None, "Account default", ""), *list_models(backends["codex"].codex_home)]
    if "claude" in backends:
        models += CLAUDE_MODELS
    memory = session_log_path(datetime.now()).parent / "model"
    wanted = args.model or (memory.read_text(encoding="utf-8").strip() if memory.is_file() else "")
    start = next((m for m in models if wanted and _key(m) == _parse_model(wanted)), models[0])
    if args.model and _key(start) != _parse_model(args.model):
        parser.error(f"unknown model {args.model}")
    session = PlanningSession(
        vault=args.vault.expanduser(), model=backends[start.provider].with_model(start.slug),
        timezone_name=zone_name, mode=args.mode,
        activitywatch=None if args.no_activitywatch else ActivityWatchPolicy(), backends=backends,
        kit_dir=default_state_dir(),
        on_model_change=lambda m: memory.write_text(f"{m.provider}:{m.slug or 'default'}", encoding="utf-8"))
    session.log_path = session_log_path(session.now())
    return run(session, models=[] if args.model else models)


if __name__ == "__main__":
    raise SystemExit(main())

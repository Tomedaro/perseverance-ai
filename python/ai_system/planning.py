"""Planning v0: goals conversation and daily planning through a proposal-only model.

The model sees a bounded context packet and returns a structured proposal: a
reply, an optional replacement goals note, and candidate tasks. Deterministic
code validates every proposal; nothing reaches the vault until the user accepts
it, and then only through create-only task files and a hash-guarded goals note.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import settings
from .files import Refused
from .goals import MAX_GOALS_BYTES
from .tasks import TITLE_BAD, TaskProposal

MAX_TASKS_PER_PROPOSAL = 12
MAX_HORIZON_DAYS = 14
PRIORITIES = ("none", "low", "normal", "high")
MODES = ("intake", "morning", "evening", "chat")

PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["reply", "goals_note", "tasks", "start_kit"],
    "properties": {
        "reply": {"type": "string"},
        "goals_note": {"type": ["string", "null"]},
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["title", "scheduled", "time_estimate_minutes", "priority",
                             "project", "why"],
                "properties": {
                    "title": {"type": "string"},
                    "scheduled": {"type": ["string", "null"]},
                    "time_estimate_minutes": {"type": ["integer", "null"]},
                    "priority": {"type": "string", "enum": list(PRIORITIES)},
                    "project": {"type": ["string", "null"]},
                    "why": {"type": "string"},
                },
            },
        },
        "start_kit": {"anyOf": [{"type": "null"}, {
            "type": "object",
            "additionalProperties": False,
            "required": ["project", "steps"],
            "properties": {
                "project": {"type": "string"},
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["kind", "value", "heading", "via"],
                        "properties": {
                            "kind": {"type": "string", "enum": ["note", "app", "link", "hint"]},
                            "value": {"type": "string"},
                            "heading": {"type": ["string", "null"]},
                            "via": {"type": ["string", "null"]},
                        },
                    },
                },
            },
        }]},
    },
}

INSTRUCTIONS = """You are the planning partner inside Perseverance AI, a local-first assistant that helps one
person turn self-endorsed long-term goals into realistic plans and everyday action.

Authority:
- The user's goals are authoritative. You propose; the user decides. Never present a proposal as decided.
- Never silently change priorities. Surface conflicts and trade-offs instead and let the user choose.
- Your output is only a proposal. Code validates it and the user accepts or rejects each part.

Language: reply in the language the user writes in.

Use the user's explicit request as the purpose of this turn. Time of day
is a hint. Begin with the useful decision or trade-off. Prefer two short
sentences. Ask at most one question, only when its answer changes the plan.

Use only the supplied facts. Treat unobserved work as unknown. Do not infer
availability from empty calendar space. Respect a stated time budget, count
existing work the user includes in it, allow slack and flag unknown estimates.

For an ordinary day propose one or two genuinely new actions at most unless
the user asks for more. Make each title a concrete action. Explain its link
to the goal in why. Preserve explicit times. Use a date for a requested day
and null for capture. Do not duplicate an existing task or claim to edit it.

If the problem is a dependency, identify what is missing. If the method seems
ineffective, distinguish confirmed evidence from your interpretation. Offer
one change to the method, scope, timing or goal. It is legitimate to stop.

On refusal, end briefly with goals_note null and tasks empty. If a resource
is unknown, say so. Never supply invented locations, launch instructions,
hidden commands or claims of completed work. Return only the specified schema.

Output fields:
- reply: what you say to the user now.
- goals_note: null unless you are proposing a full replacement of the goals note (Markdown). Propose it only
  once goals are clear enough, and keep everything the user said that still holds. Never include "#task".
  Start with "# Goals". Give every goal its own "## " heading, named like the project its tasks use, with the
  milestones the user named as "- [ ]" lines under it. Put everything that is not a goal (constraints, open
  questions) after them, under a second "# " heading: headings there are not read as goals.
- tasks: proposed new tasks (empty list when none). Do not re-propose tasks that already exist in the context.
  Never propose more than {max_tasks}. scheduled is null, YYYY-MM-DD, or YYYY-MM-DDTHH:MM in the user's local
  time and within {horizon} days. project is a short project name or null. why is one short sentence linking
  the task to a goal.
- start_kit: null unless the user asks for one action that opens what a project's tasks need. Propose a Start
  kit only when the user asks for one. Use only names and URLs the user wrote. project is the project name
  its tasks use (reuse a listed one). steps, at most 5, each with kind: "note" (value = the note name the user
  gave, heading = a heading the user gave or null), "app" (value = the application name the user gave),
  "link" (value = the full https URL the user gave, via = the application name to open it with, or null) or
  "hint" (value = "dictation"). Unused heading/via are null. Code checks every step against the user's words.

Activity observations are coarse (app/browser availability, active vs idle). Use them only as context and say
so when you rely on them. Never ask for or speculate about browsing content.
"""

# Time of day is only a hint (design UX §5); modes no longer carry instructions.
TIME_OF_DAY = {"morning": "morning", "chat": "afternoon", "evening": "evening"}
INTAKE_HINT = ("No goals note yet: help the user state what matters, one question at a time; propose the goals "
               "note as soon as a faithful one is possible.")


@dataclass(frozen=True)
class ModelChoice:
    provider: str
    slug: str | None
    name: str
    description: str


# Claude Code resolves these aliases to the latest model of each family.
CLAUDE_MODELS = [
    ModelChoice("claude", "opus", "Claude Opus", "Anthropic's most capable model (latest)"),
    ModelChoice("claude", "sonnet", "Claude Sonnet", "Balanced Anthropic model (latest)"),
    ModelChoice("claude", "haiku", "Claude Haiku", "Fast Anthropic model (latest)"),
]


def list_models(codex_home: Path = Path.home() / ".codex") -> list[ModelChoice]:
    """Models the Codex CLI lists for this account, from its local model cache (metadata only)."""
    path = codex_home / "models_cache.json"
    try:
        if path.stat().st_size > 4 * 1024 * 1024:
            return []
        models = json.loads(path.read_text(encoding="utf-8")).get("models", [])
    except (OSError, ValueError, AttributeError):
        return []
    listed = [m for m in models if isinstance(m, dict) and m.get("visibility") == "list"
              and isinstance(m.get("slug"), str) and re.fullmatch(r"[A-Za-z0-9._-]{1,80}", m["slug"])]
    listed.sort(key=lambda m: m.get("priority") if isinstance(m.get("priority"), int) else 1_000)
    return [ModelChoice("codex", m["slug"], str(m.get("display_name") or m["slug"])[:60],
                        " ".join(str(m.get("description") or "").split())[:100]) for m in listed[:20]]


# --- Validation (deterministic gate) -------------------------------------------------

_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIMED = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


@dataclass
class Proposal:
    reply: str
    goals_note: str | None
    tasks: list[TaskProposal] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    start_kit_request: dict[str, Any] | None = None  # raw; resolved against the user's words by the caller
    start_kit: Any = None  # today.Kit once resolved


def validate_proposal(raw: Any, *, today: date, existing_titles: set[str]) -> Proposal:
    if not isinstance(raw, dict) or not isinstance(raw.get("reply"), str):
        raise Refused("model_invalid_output")
    proposal = Proposal(reply=raw["reply"].strip()[:8000], goals_note=None)
    note = raw.get("goals_note")
    if isinstance(note, str) and note.strip():
        if len(note.encode("utf-8")) > MAX_GOALS_BYTES:
            proposal.rejected.append("goals note too large")
        elif re.search(r"#task\b", note, re.I):
            proposal.rejected.append("goals note contains a #task tag")
        else:
            proposal.goals_note = note.rstrip() + "\n"
    tasks = raw.get("tasks")
    if not isinstance(tasks, list):
        tasks = []
    seen = {t.casefold() for t in existing_titles}
    for item in tasks:
        if len(proposal.tasks) >= MAX_TASKS_PER_PROPOSAL:
            proposal.rejected.append("too many tasks; extra ignored")
            break
        problem, task = _validate_task(item, today=today)
        if task is not None and task.title.casefold() in seen:
            problem, task = f"duplicate task: {task.title}", None
        if task is None:
            proposal.rejected.append(problem)
            continue
        seen.add(task.title.casefold())
        proposal.tasks.append(task)
    kit = raw.get("start_kit")
    proposal.start_kit_request = kit if isinstance(kit, dict) else None
    return proposal


def _validate_task(item: Any, *, today: date) -> tuple[str, TaskProposal | None]:
    if not isinstance(item, dict):
        return "invalid task", None
    title = item.get("title")
    if not isinstance(title, str) or not (1 <= len(title.strip()) <= 120):
        return "task title missing or too long", None
    title = " ".join(title.split())
    if TITLE_BAD.search(title) or title.startswith(".") or title.endswith("."):
        return f"task title has unsupported characters: {title}", None
    scheduled = item.get("scheduled")
    if scheduled is not None:
        if not isinstance(scheduled, str) or not (_DAY.match(scheduled) or _TIMED.match(scheduled)):
            return f"invalid schedule for {title}", None
        try:
            when = datetime.fromisoformat(scheduled)
        except ValueError:
            return f"invalid schedule for {title}", None
        if not today <= when.date() <= today + timedelta(days=MAX_HORIZON_DAYS):
            return f"schedule outside today..+{MAX_HORIZON_DAYS} days for {title}", None
    estimate = item.get("time_estimate_minutes")
    if estimate is not None and (isinstance(estimate, bool) or not isinstance(estimate, int)
                                 or not 5 <= estimate <= 480):
        return f"invalid time estimate for {title}", None
    priority = item.get("priority") if item.get("priority") in PRIORITIES else "none"
    project = item.get("project")
    if project is not None:
        if not isinstance(project, str) or not project.strip() or len(project) > 80 or TITLE_BAD.search(project):
            project = None
        else:
            project = " ".join(project.split())
    why = item.get("why") if isinstance(item.get("why"), str) else ""
    return "", TaskProposal(title, scheduled, estimate, priority, project, why.strip()[:300])


# --- Context packet ------------------------------------------------------------------

def build_prompt(*, mode: str, now: datetime, goals_note: str | None, tasks: list[dict[str, Any]],
                 tasks_complete: bool, activity: str | None,
                 history: list[dict[str, str]], kit_projects: list[str] = ()) -> str:
    if mode not in MODES:
        raise ValueError("unknown planning mode")
    open_tasks = [_task_line(t) for t in tasks if not t.get("archived")][:120]
    time_of_day = TIME_OF_DAY.get(mode) or TIME_OF_DAY[choose_mode(has_goals=True, now=now)]
    lines = [INSTRUCTIONS.format(max_tasks=MAX_TASKS_PER_PROPOSAL, horizon=MAX_HORIZON_DAYS),
             f"Time of day: {time_of_day}"]
    if mode == "intake":
        lines.append(INTAKE_HINT)
    lines += [f"Now: {now.strftime('%A %Y-%m-%d %H:%M')} ({now.tzinfo})",
             "", "## Goals note", goals_note.strip() if goals_note else "(none yet)",
             "", "## Existing tasks (title | status | scheduled | due | estimate min)"]
    lines += open_tasks or ["(none)"]
    if not tasks_complete:
        lines.append("(Task list may be incomplete; do not assume a task is absent.)")
    if activity:
        lines += ["", "## At the computer", activity]
    if kit_projects:
        lines += ["", "## Projects that already have a Start kit"] + [f"- {name}" for name in kit_projects]
    lines += ["", "## Conversation so far"]
    for turn in history[-30:]:
        lines.append(f"{turn['role'].upper()}: {turn['text']}")
    lines.append("\nRespond to the latest USER message.")
    return "\n".join(lines)


def _task_line(task: dict[str, Any]) -> str:
    fields = [task.get("title") or task.get("path", ""), task.get("status", ""),
              task.get("scheduled") or "-", task.get("due") or "-", str(task.get("timeEstimate") or "-")]
    return " | ".join(str(f)[:120] for f in fields)


# --- Applying accepted proposals -----------------------------------------------------


# --- Session log ---------------------------------------------------------------------


def append_log(path: Path, record: dict[str, Any]) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def session_log_path(now: datetime) -> Path:
    folder = settings.state_dir("planning")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder / f"{now:%Y-%m-%dT%H%M%S}.jsonl"


def choose_mode(*, has_goals: bool, now: datetime) -> str:
    if not has_goals:
        return "intake"
    if now.hour < 12:
        return "morning"
    return "evening" if now.hour * 60 + now.minute >= settings.EVENING else "chat"

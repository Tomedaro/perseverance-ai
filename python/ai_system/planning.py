"""Planning v0: goals conversation and daily planning through a proposal-only model.

The model sees a bounded context packet and returns a structured proposal: a
reply, an optional replacement goals note, and candidate tasks. Deterministic
code validates every proposal; nothing reaches the vault until the user accepts
it, and then only through create-only task files and a hash-guarded goals note.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

GOALS_NOTE = "Perseverance/Goals.md"
DEFAULT_TASKS_FOLDER = "TaskNotes/Tasks"
MAX_GOALS_BYTES = 32 * 1024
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


class PlanningUnavailable(RuntimeError):
    """The model could not produce a proposal; ``code`` is safe to show and log."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code if not detail else f"{code}: {detail}")
        self.code = code
        self.detail = detail


class PlanningModel(Protocol):
    provider: str
    model: str | None

    def propose(self, prompt: str) -> dict[str, Any]: ...

    def with_model(self, slug: str | None) -> PlanningModel: ...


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


def _sandbox(bwrap: str, tool: str, *, state: Path, state_target: str, work: Path,
             env: dict[str, str]) -> list[str]:
    """Only the tool's own login state and an empty work dir are visible; vault and home are hidden."""
    # Mount order matters: an executable outside /nix (tests) is bound after the tmpfs layers.
    extra = [] if tool.startswith("/nix/") else ["--ro-bind", tool, tool]
    argv = [bwrap, "--die-with-parent", "--unshare-pid", "--new-session",
            "--ro-bind", "/nix", "/nix", "--ro-bind", "/etc", "/etc",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home", *extra,
            "--bind", str(state), state_target, "--bind", str(work), "/work",
            "--clearenv", "--setenv", "PATH", os.environ.get("PATH", "/usr/bin"),
            "--setenv", "HOME", "/home/user", "--setenv", "LANG", "C.UTF-8"]
    for key, value in env.items():
        argv += ["--setenv", key, value]
    return [*argv, "--chdir", "/work"]


def _run(argv: list[str], prompt: str, timeout: int) -> tuple[int, str]:
    try:
        done = subprocess.run(argv, input=prompt.encode("utf-8"), capture_output=True,
                              timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        raise PlanningUnavailable("model_timeout") from error
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def _find(name: str, override: str) -> str:
    found = os.environ.get(override) or shutil.which(name)
    bwrap = shutil.which("bwrap")
    if not found or not bwrap:
        raise PlanningUnavailable("model_tool_missing", f"{name} and bwrap must be on PATH")
    return str(Path(found).resolve())


# With its own instructions, Codex is a plain question-and-answer call: no date, folder, permissions, skills or
# agent persona in the prompt, and no shell, web, image or plugin tools. `codex debug prompt-input` with these
# flags shows what is left: the instructions, the prompt, and helper tools that cannot read files.
_BARE_CODEX = [
    *(word for setting in ("include_environment_context=false", "include_permissions_instructions=false",
                           "include_apps_instructions=false", "include_collaboration_mode_instructions=false",
                           "skills.include_instructions=false", "project_doc_max_bytes=0", 'web_search="disabled"',
                           'model_instructions_file="/work/instructions.md"') for word in ("-c", setting)),
    *(word for feature in ("shell_tool", "unified_exec", "code_mode_host", "multi_agent", "view_image", "goals",
                           "image_generation", "browser_use", "browser_use_external", "in_app_browser", "computer_use",
                           "tool_suggest", "sleep_tool", "plugins", "apps", "remote_plugin", "skill_search", "hooks")
      for word in ("--disable", feature))]


@dataclass(frozen=True)
class CodexModel:
    """Proposal-only call through the user's Codex CLI (ChatGPT login), sandboxed."""

    codex: str
    bwrap: str
    codex_home: Path = Path.home() / ".codex"
    model: str | None = None
    reasoning_effort: str = "medium"
    timeout_seconds: int = 300
    provider: str = "codex"
    schema: dict[str, Any] = field(default_factory=lambda: PROPOSAL_SCHEMA)
    instructions: str | None = None  # replaces Codex's own instructions and everything it adds

    @classmethod
    def from_path(cls, **kw: Any) -> CodexModel:
        return cls(codex=_find("codex", "PERSEVERANCE_CODEX"),
                   bwrap=str(Path(shutil.which("bwrap")).resolve()), **kw)

    def with_model(self, slug: str | None) -> CodexModel:
        return replace(self, model=slug)

    def argv(self, work: Path) -> list[str]:
        command = [self.codex, "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
                   "-s", "read-only", "-c", f'model_reasoning_effort="{self.reasoning_effort}"',
                   "--output-schema", "/work/schema.json", "-o", "/work/out.json"]
        if self.model:
            command += ["-m", self.model]
        if self.instructions is not None:
            command += _BARE_CODEX
        return [*_sandbox(self.bwrap, self.codex, state=self.codex_home, state_target="/home/user/.codex",
                          work=work, env={"CODEX_HOME": "/home/user/.codex"}), *command, "-"]

    def propose(self, prompt: str) -> dict[str, Any]:
        if not self.codex_home.is_dir():
            raise PlanningUnavailable("model_not_logged_in", "no Codex home; run `codex login`")
        with tempfile.TemporaryDirectory(prefix="perseverance-plan-") as tmp:
            work = Path(tmp)
            (work / "schema.json").write_text(json.dumps(self.schema), encoding="utf-8")
            if self.instructions is not None:
                (work / "instructions.md").write_text(self.instructions, encoding="utf-8")
            code, log = _run(self.argv(work), prompt, self.timeout_seconds)
            out = work / "out.json"
            if code != 0 or not out.is_file():
                raise PlanningUnavailable(*_classify_failure(log, login_hint="run `codex login`"))
            try:
                return json.loads(out.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as error:
                raise PlanningUnavailable("model_invalid_output") from error


CLAUDE_LOGIN_HINT = "run `nix run ~/perseverance-ai -- --login-claude`"


def claude_config_dir() -> Path:
    return Path(os.environ.get("PERSEVERANCE_CLAUDE_CONFIG") or Path.home() / ".claude")


@dataclass(frozen=True)
class ClaudeModel:
    """Proposal-only call through Claude Code (Claude subscription login), sandboxed, with no tools."""

    claude: str
    bwrap: str
    config_dir: Path = field(default_factory=claude_config_dir)
    model: str | None = "sonnet"
    timeout_seconds: int = 300
    provider: str = "claude"

    @classmethod
    def from_path(cls, **kw: Any) -> ClaudeModel:
        return cls(claude=_find("claude", "PERSEVERANCE_CLAUDE"),
                   bwrap=str(Path(shutil.which("bwrap")).resolve()), **kw)

    def with_model(self, slug: str | None) -> ClaudeModel:
        return replace(self, model=slug or "sonnet")

    def argv(self, work: Path) -> list[str]:
        command = [self.claude, "-p", "--output-format", "json", "--json-schema", json.dumps(PROPOSAL_SCHEMA),
                   "--tools", "", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config",
                   "--system-prompt", "You are the planning partner described in the user message. "
                   "Answer only through the structured output.", "--model", self.model or "sonnet"]
        return [*_sandbox(self.bwrap, self.claude, state=self.config_dir, state_target="/home/user/.claude",
                          work=work, env={"CLAUDE_CONFIG_DIR": "/home/user/.claude",
                                          "DISABLE_AUTOUPDATER": "1"}), *command]

    def propose(self, prompt: str) -> dict[str, Any]:
        if not (self.config_dir / ".credentials.json").is_file():
            raise PlanningUnavailable("model_not_logged_in", CLAUDE_LOGIN_HINT)
        with tempfile.TemporaryDirectory(prefix="perseverance-plan-") as tmp:
            code, log = _run(self.argv(Path(tmp)), prompt, self.timeout_seconds)
        try:
            result = json.loads(log[log.index("{"):log.rindex("}") + 1])
        except ValueError:
            raise PlanningUnavailable(*_classify_failure(log, login_hint=CLAUDE_LOGIN_HINT)) from None
        if not isinstance(result, dict):
            raise PlanningUnavailable("model_invalid_output")
        if result.get("is_error") or code != 0:
            raise PlanningUnavailable(*_classify_failure(str(result.get("result", "")),
                                                         login_hint=CLAUDE_LOGIN_HINT))
        output = result.get("structured_output")
        if not isinstance(output, dict):
            raise PlanningUnavailable("model_invalid_output")
        return output


def _classify_failure(log: str, *, login_hint: str) -> tuple[str, str]:
    if re.search(r"usage limit|rate limit|quota|hit your limit|limit reached", log, re.I):
        retry = re.search(r"((?:try again at|resets) [^.\n·|]+)", log, re.I)
        return "model_usage_limit", retry.group(1).strip() if retry else ""
    if re.search(r"model.{0,40}(not found|not supported|does not exist|unknown|not available)", log, re.I):
        return "model_unavailable", ""
    if re.search(r"not logged in|login|401|unauthori[sz]ed", log, re.I):
        return "model_not_logged_in", login_hint
    if re.search(r"network|connect|dns|timed? ?out", log, re.I):
        return "model_network_error", ""
    return "model_failed", ""


# --- Validation (deterministic gate) -------------------------------------------------

_TITLE_BAD = re.compile(r"[\\/:*?\"<>|#\[\]^\x00-\x1f]")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIMED = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


@dataclass
class TaskProposal:
    title: str
    scheduled: str | None
    time_estimate: int | None
    priority: str
    project: str | None
    why: str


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
        raise PlanningUnavailable("model_invalid_output")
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
    if _TITLE_BAD.search(title) or title.startswith(".") or title.endswith("."):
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
        if not isinstance(project, str) or not project.strip() or len(project) > 80 or _TITLE_BAD.search(project):
            project = None
        else:
            project = " ".join(project.split())
    why = item.get("why") if isinstance(item.get("why"), str) else ""
    return "", TaskProposal(title, scheduled, estimate, priority, project, why.strip()[:300])


# --- Context packet ------------------------------------------------------------------

def build_prompt(*, mode: str, now: datetime, goals_note: str | None, tasks: list[dict[str, Any]],
                 tasks_complete: bool, situation: dict[str, Any] | None,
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
    if situation:
        lines += ["", "## Current observation", json.dumps(situation, sort_keys=True)]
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


def situation_summary(situation: dict[str, Any]) -> dict[str, Any]:
    """Coarse, label-free observation for the model."""
    desktop = situation.get("observations", {}).get("desktop", {})
    return {"desktop_availability": desktop.get("availability"),
            "activity_state": desktop.get("activity_state"),
            "declared_intent_status": situation.get("declared_intent", {}).get("resolution_status")}


# --- Applying accepted proposals -----------------------------------------------------

def read_goals_note(vault: Path) -> tuple[str | None, str]:
    path = vault / GOALS_NOTE
    if not path.is_file():
        return None, ""
    data = path.read_bytes()[:MAX_GOALS_BYTES + 1]
    return data.decode("utf-8", "replace"), hashlib.sha256(data).hexdigest()


def write_goals_note(vault: Path, text: str, *, expected_hash: str) -> Path:
    """Replace the goals note only if it is unchanged since it was read."""
    path = vault / GOALS_NOTE
    _ensure_inside(vault, path)
    _, current = read_goals_note(vault)
    if current != expected_hash:
        raise PlanningUnavailable("goals_note_changed", "the goals note changed since it was read")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".goals-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(text)
    os.replace(tmp, path)
    return path


def render_task(task: TaskProposal, *, created: datetime) -> str:
    stamp = created.isoformat(timespec="milliseconds")
    lines = ["---", f"title: {json.dumps(task.title, ensure_ascii=False)}", "status: open",
             f"priority: {task.priority}"]
    if task.scheduled:
        lines.append(f"scheduled: {json.dumps(task.scheduled)}")
    if task.time_estimate:
        lines.append(f"timeEstimate: {task.time_estimate}")
    if task.project:
        lines += ["projects:", f"  - {json.dumps(task.project, ensure_ascii=False)}"]
    lines += [f"dateCreated: {json.dumps(stamp)}", f"dateModified: {json.dumps(stamp)}",
              "tags:", "  - task", "createdBy: perseverance-planning", "---", ""]
    if task.why:
        lines += [task.why, ""]
    return "\n".join(lines)


def tasks_folder(vault: Path) -> str:
    """The TaskNotes creation folder configured in the vault, else the plugin default."""
    try:
        settings = json.loads((vault / ".obsidian/plugins/tasknotes/data.json").read_text(encoding="utf-8"))
        folder = settings.get("tasksFolder")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_TASKS_FOLDER
    if not isinstance(folder, str) or not folder.strip():
        return DEFAULT_TASKS_FOLDER
    relative = Path(folder.strip())
    if relative.is_absolute() or ".." in relative.parts:
        raise PlanningUnavailable("unsafe_path", "configured tasks folder")
    return relative.as_posix()


def create_task(vault: Path, task: TaskProposal, *, created: datetime) -> Path:
    """Create a new TaskNotes task file; never overwrites an existing note."""
    path = vault / tasks_folder(vault) / f"{task.title}.md"
    _ensure_inside(vault, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except FileExistsError as error:
        raise PlanningUnavailable("task_exists", task.title) from error
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(render_task(task, created=created))
    return path


def _ensure_inside(vault: Path, path: Path) -> None:
    root = vault.resolve()
    parent = path.parent
    while not parent.exists():
        parent = parent.parent
    if not parent.resolve().is_relative_to(root):
        raise PlanningUnavailable("unsafe_path")


# --- Session log ---------------------------------------------------------------------

def session_log_path(now: datetime) -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    folder = base / "perseverance-ai" / "planning"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder / f"{now.strftime('%Y-%m-%dT%H%M%S')}.jsonl"


def append_log(path: Path, record: dict[str, Any]) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def choose_mode(*, has_goals: bool, now: datetime) -> str:
    if not has_goals:
        return "intake"
    if now.hour < 12:
        return "morning"
    if now.hour >= 18:
        return "evening"
    return "chat"


def local_zone_name() -> str:
    tz = os.environ.get("TZ")
    if tz and not tz.startswith(":"):
        return tz
    target = os.path.realpath("/etc/localtime")
    if "zoneinfo/" in target:
        return target.split("zoneinfo/", 1)[1]
    return "UTC"

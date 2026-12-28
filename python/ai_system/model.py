"""One question to ChatGPT (or, in the planner, Claude) through the user's own login, in a sandbox without his files."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

from . import settings
from .files import Refused, one_line

DAILY_CALLS = 40  # for each engine

class Model(Protocol):
    provider: str
    model: str | None

    def propose(self, prompt: str) -> dict[str, Any]: ...

    def with_model(self, slug: str | None) -> Model: ...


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
        raise Refused("model_timeout") from error
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def _find(name: str, override: str) -> str:
    found = os.environ.get(override) or shutil.which(name)
    bwrap = shutil.which("bwrap")
    if not found or not bwrap:
        raise Refused("model_tool_missing", f"{name} and bwrap must be on PATH")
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
    schema: dict[str, Any] = field(default_factory=dict)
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
            raise Refused("model_not_logged_in", "no Codex home; run `codex login`")
        with tempfile.TemporaryDirectory(prefix="perseverance-plan-") as tmp:
            work = Path(tmp)
            (work / "schema.json").write_text(json.dumps(self.schema), encoding="utf-8")
            if self.instructions is not None:
                (work / "instructions.md").write_text(self.instructions, encoding="utf-8")
            code, log = _run(self.argv(work), prompt, self.timeout_seconds)
            out = work / "out.json"
            if code != 0 or not out.is_file():
                raise Refused(*_classify_failure(log, login_hint="run `codex login`"))
            try:
                return json.loads(out.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as error:
                raise Refused("model_invalid_output") from error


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
    schema: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_path(cls, **kw: Any) -> ClaudeModel:
        return cls(claude=_find("claude", "PERSEVERANCE_CLAUDE"),
                   bwrap=str(Path(shutil.which("bwrap")).resolve()), **kw)

    def with_model(self, slug: str | None) -> ClaudeModel:
        return replace(self, model=slug or "sonnet")

    def argv(self, work: Path) -> list[str]:
        command = [self.claude, "-p", "--output-format", "json", "--json-schema", json.dumps(self.schema),
                   "--tools", "", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config",
                   "--system-prompt", "You are the planning partner described in the user message. "
                   "Answer only through the structured output.", "--model", self.model or "sonnet"]
        return [*_sandbox(self.bwrap, self.claude, state=self.config_dir, state_target="/home/user/.claude",
                          work=work, env={"CLAUDE_CONFIG_DIR": "/home/user/.claude",
                                          "DISABLE_AUTOUPDATER": "1"}), *command]

    def propose(self, prompt: str) -> dict[str, Any]:
        if not (self.config_dir / ".credentials.json").is_file():
            raise Refused("model_not_logged_in", CLAUDE_LOGIN_HINT)
        with tempfile.TemporaryDirectory(prefix="perseverance-plan-") as tmp:
            code, log = _run(self.argv(Path(tmp)), prompt, self.timeout_seconds)
        try:
            result = json.loads(log[log.index("{"):log.rindex("}") + 1])
        except ValueError:
            raise Refused(*_classify_failure(log, login_hint=CLAUDE_LOGIN_HINT)) from None
        if not isinstance(result, dict):
            raise Refused("model_invalid_output")
        if result.get("is_error") or code != 0:
            raise Refused(*_classify_failure(str(result.get("result", "")),
                                                         login_hint=CLAUDE_LOGIN_HINT))
        output = result.get("structured_output")
        if not isinstance(output, dict):
            raise Refused("model_invalid_output")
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


# --- One question ----------------------------------------------------------------------

COUNCIL = """\
You are the Council: a small circle of scientists and engineers who want one person to become capable and to live \
well. You speak with one voice: warm, exact and direct. You never flatter.
"""
PROBLEMS = {
    "model_usage_limit": "ChatGPT’s usage limit is reached.",
    "model_not_logged_in": "ChatGPT is logged out. Run “codex login” in a terminal.",
    "model_network_error": "No connection to ChatGPT.",
    "model_unavailable": "The chosen ChatGPT model isn’t available any more. Choose another in ~/NixOS.",
    "model_tool_missing": "The answering tool is missing. Reinstall Perseverance.",
}


@dataclass(frozen=True)
class Question:
    """What one feature asks ChatGPT, and what the user is told when no answer comes."""
    instructions: str
    schema: dict[str, Any]
    seconds: int
    nothing: str  # it answered nothing useful, for no known reason
    instead: str = ""  # what he can do without an answer

    def model(self) -> CodexModel:
        return CodexModel.from_path(model=settings.MODEL, schema=self.schema, instructions=self.instructions,
                                    timeout_seconds=self.seconds)

    def told(self, code: str, detail: str = "") -> str:
        if code == "model_usage_limit" and detail:  # when it ends, as ChatGPT says it
            when = one_line(detail, 60)
            return f"{PROBLEMS[code]} {when[:1].upper()}{when[1:]}. {self.instead}"
        return f"{PROBLEMS[code]} {self.instead}" if code in PROBLEMS else self.nothing

    def limit(self, calls: int) -> str:
        return f"{calls} questions today is the limit. {self.instead}"

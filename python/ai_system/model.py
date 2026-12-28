"""One question to ChatGPT or Claude through the user's own login, in a sandbox without his files."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import settings
from .files import Refused, one_line

DAILY_CALLS = 40  # for each engine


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


def _find(name: str) -> dict[str, str]:
    found = shutil.which(name)
    bwrap = shutil.which("bwrap")
    if not found or not bwrap:
        raise Refused("model_tool_missing", f"{name} and bwrap must be on PATH")
    return {name: str(Path(found).resolve()), "bwrap": str(Path(bwrap).resolve())}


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
    model: str
    schema: dict[str, Any]
    instructions: str  # replaces Codex's own instructions and everything it adds
    timeout_seconds: int = 300
    codex_home: Path = Path.home() / ".codex"

    @classmethod
    def from_path(cls, **kw: Any) -> CodexModel:
        return cls(**_find("codex"), **kw)

    def argv(self, work: Path) -> list[str]:
        command = [self.codex, "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
                   "-s", "read-only", "-c", 'model_reasoning_effort="medium"', "-m", self.model,
                   "--output-schema", "/work/schema.json", "-o", "/work/out.json", *_BARE_CODEX]
        return [*_sandbox(self.bwrap, self.codex, state=self.codex_home, state_target="/home/user/.codex",
                          work=work, env={"CODEX_HOME": "/home/user/.codex"}), *command, "-"]

    def propose(self, prompt: str) -> dict[str, Any]:
        if not self.codex_home.is_dir():
            raise Refused("model_not_logged_in")
        with tempfile.TemporaryDirectory(prefix="perseverance-") as tmp:
            work = Path(tmp)
            (work / "schema.json").write_text(json.dumps(self.schema), encoding="utf-8")
            (work / "instructions.md").write_text(self.instructions, encoding="utf-8")
            code, log = _run(self.argv(work), prompt, self.timeout_seconds)
            out = work / "out.json"
            if code != 0 or not out.is_file():
                raise Refused(*_classify_failure(log))
            try:
                return json.loads(out.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as error:
                raise Refused("model_invalid_output") from error


@dataclass(frozen=True)
class ClaudeModel:
    """Proposal-only call through Claude Code (Claude subscription login), sandboxed, with no tools."""

    claude: str
    bwrap: str
    model: str
    schema: dict[str, Any]
    instructions: str  # replaces Claude Code's own
    timeout_seconds: int = 300
    claude_home: Path = Path.home() / ".claude"

    @classmethod
    def from_path(cls, **kw: Any) -> ClaudeModel:
        return cls(**_find("claude"), **kw)

    def argv(self, work: Path) -> list[str]:
        command = [self.claude, "-p", "--output-format", "json", "--json-schema", json.dumps(self.schema),
                   "--tools", "", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config",
                   "--system-prompt", self.instructions, "--model", self.model]
        return [*_sandbox(self.bwrap, self.claude, state=self.claude_home, state_target="/home/user/.claude",
                          work=work, env={"CLAUDE_CONFIG_DIR": "/home/user/.claude",
                                          "DISABLE_AUTOUPDATER": "1"}), *command]

    def propose(self, prompt: str) -> dict[str, Any]:
        if not (self.claude_home / ".credentials.json").is_file():
            raise Refused("model_not_logged_in")
        with tempfile.TemporaryDirectory(prefix="perseverance-") as tmp:
            code, log = _run(self.argv(Path(tmp)), prompt, self.timeout_seconds)
        try:
            result = json.loads(log[log.index("{"):log.rindex("}") + 1])
        except ValueError:
            raise Refused(*_classify_failure(log)) from None
        if not isinstance(result, dict):
            raise Refused("model_invalid_output")
        if result.get("is_error") or code != 0:
            raise Refused(*_classify_failure(str(result.get("result", ""))))
        output = result.get("structured_output")
        if not isinstance(output, dict):
            raise Refused("model_invalid_output")
        return output


def _classify_failure(log: str) -> tuple[str, str]:
    """Its code and, at a usage limit, when it ends."""
    if re.search(r"usage limit|rate limit|quota|hit your limit|limit reached", log, re.I):
        retry = re.search(r"((?:try again at|resets) [^.\n·|]+)", log, re.I)
        return "model_usage_limit", retry.group(1).strip() if retry else ""
    if re.search(r"model.{0,40}(not found|not supported|does not exist|unknown|not available)", log, re.I):
        return "model_unavailable", ""
    if re.search(r"not logged in|login|401|unauthori[sz]ed", log, re.I):
        return "model_not_logged_in", ""
    if re.search(r"network|connect|dns|timed? ?out", log, re.I):
        return "model_network_error", ""
    return "model_failed", ""


# --- One question ----------------------------------------------------------------------

COUNCIL = """\
You are the Council: a small circle of scientists and engineers who want one person to become capable and to live \
well. You speak with one voice: warm, exact and direct. You never flatter.
"""
CHATGPT, CLAUDE = "chatgpt", "claude"  # which of them answers; ChatGPT, unless the user chose
NAMES = {CHATGPT: "ChatGPT", CLAUDE: "Claude"}
_TOOLS: dict[str, Any] = {CHATGPT: CodexModel, CLAUDE: ClaudeModel}
_LOGIN = {CHATGPT: "codex login", CLAUDE: "nix run ~/perseverance-ai"}
_PROBLEMS = {
    "model_usage_limit": "{name}’s usage limit is reached.",
    "model_not_logged_in": "{name} is logged out. Run “{login}” in a terminal.",
    "model_network_error": "No connection to {name}.",
    "model_unavailable": "The chosen {name} model isn’t available any more. Choose another in ~/NixOS.",
    "model_tool_missing": "The answering tool is missing. Reinstall Perseverance.",
}


def problem(code: str, who: str = CHATGPT) -> str | None:
    """What the user is told, for the failures he can do something about."""
    return _PROBLEMS[code].format(name=NAMES[who], login=_LOGIN[who]) if code in _PROBLEMS else None


def missing_login(who: str) -> str:
    """Known before anything is asked for Claude only: ChatGPT's login may also be kept in a keyring."""
    ready = who != CLAUDE or (ClaudeModel.claude_home / ".credentials.json").is_file()
    return "" if ready else problem("model_not_logged_in", who)


@dataclass(frozen=True)
class Question:
    """What one feature asks, and what the user is told when no answer comes."""
    instructions: str
    schema: dict[str, Any]
    seconds: int
    nothing: str  # it answered nothing useful, for no known reason
    instead: str = ""  # what he can do without an answer

    def model(self, who: str = CHATGPT) -> CodexModel | ClaudeModel:
        return _TOOLS[who].from_path(model=settings.MODELS[who], schema=self.schema, instructions=self.instructions,
                                     timeout_seconds=self.seconds)

    def told(self, code: str, detail: str = "", who: str = CHATGPT) -> str:
        found = problem(code, who)
        if found is None:
            return self.nothing
        when = one_line(detail, 60) if code == "model_usage_limit" else ""  # when it ends, as the model's own tool says it
        return f"{found} {when[:1].upper()}{when[1:]}. {self.instead}" if when else f"{found} {self.instead}"

    def limit(self, calls: int) -> str:
        return f"{calls} questions today is the limit. {self.instead}"

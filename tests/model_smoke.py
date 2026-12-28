#!/usr/bin/env python3
"""The one question to a model: what its tool can see and do in the sandbox, and how its failures are told apart."""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
from pathlib import Path
from unittest import mock

from ai_system.files import Refused
from ai_system.model import ClaudeModel, CodexModel, Question, missing_login

ASKED = {"model": "m", "schema": {"type": "object"}, "instructions": "You are the Council."}


def _fake_tool(folder: Path, name: str, body: str) -> Path:
    bash = os.path.realpath(shutil.which("bash"))
    script = folder / name
    script.write_text(f"#!{bash}\n{body}\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


def test_codex_sandbox_sees_only_codex_home_and_empty_workdir():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "codex-home"
        home.mkdir()
        (home / "auth.json").write_text("{}", encoding="utf-8")
        (root / "private.md").write_text("secret", encoding="utf-8")
        body = (
            'out=""; for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done\n'
            'prompt=$(cat)\n'
            'listing=$(ls -A /home /home/user /work | tr "\\n" " ")\n'
            'schema=$([ -f /work/schema.json ] && echo yes)\n'
            f'test -e {root}/private.md && leak=yes || leak=no\n'
            'printf \'{"reply":"%s|%s|%s|%s","goals_note":null,"tasks":[]}\' '
            '"$listing" "$schema" "$leak" "${#prompt}" > "$out"'
        )
        model = CodexModel(codex=str(_fake_tool(root, "codex", body)), bwrap=shutil.which("bwrap"), codex_home=home, **ASKED)
        reply = model.propose("hello world")["reply"]
        listing, schema, leak, length = reply.split("|")
        assert schema == "yes" and length == "11", reply
        assert leak == "no", "temp folder outside the sandbox must be hidden"
        assert listing.split() == ["/home:", "user", "/home/user:", ".codex", "/work:", "instructions.md", "schema.json"], listing


def test_codex_failures_are_classified_without_raw_logs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "codex-home"
        home.mkdir()
        cases = {
            "model_usage_limit": "echo \"ERROR: You've hit your usage limit. Upgrade. or try again at Nov 29th, 2026 2:15 AM.\" >&2; exit 1",
            "model_not_logged_in": "echo 'Not logged in' >&2; exit 1",
            "model_invalid_output": 'for a in "$@"; do [ "$p" = "-o" ] && echo "{not json" > "$a"; p="$a"; done',
            "model_unavailable": "echo 'error: The model gpt-x does not exist or you do not have access' >&2; exit 1",
        }
        for code, body in cases.items():
            folder = root / code
            folder.mkdir()
            model = CodexModel(codex=str(_fake_tool(folder, "codex", body)), bwrap=shutil.which("bwrap"), codex_home=home, **ASKED)
            try:
                model.propose("x")
            except Refused as error:
                assert error.code == code, (code, error)
                if code == "model_usage_limit":
                    assert "2:15 AM" in error.detail
            else:
                raise AssertionError(code)
        missing = CodexModel(codex="/nonexistent", bwrap=shutil.which("bwrap"), codex_home=root / "absent", **ASKED)
        try:
            missing.propose("x")
        except Refused as error:
            assert error.code == "model_not_logged_in"


def test_claude_runs_toolless_in_sandbox_and_returns_structured_output():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        config = root / "claude-config"
        config.mkdir()
        (config / ".credentials.json").write_text("{}", encoding="utf-8")
        (root / "private.md").write_text("secret", encoding="utf-8")
        body = (
            'prompt=$(cat); tools=no; schema=no; prev=""\n'
            'for a in "$@"; do [ "$prev" = "--tools" ] && [ -z "$a" ] && tools=empty; '
            '[ "$prev" = "--json-schema" ] && schema=yes; [ "$prev" = "--system-prompt" ] && told="$a"; prev="$a"; done\n'
            'listing=$(ls -A /home /home/user | tr "\\n" " ")\n'
            f'test -e {root}/private.md && leak=yes || leak=no\n'
            'printf \'{"type":"result","is_error":false,"result":"","structured_output":'
            '{"reply":"%s|%s|%s|%s|%s|%s|%s","goals_note":null,"tasks":[]}}\' '
            '"$tools" "$schema" "$CLAUDE_CONFIG_DIR" "$listing" "$leak" "${#prompt}" "$told"'
        )
        model = ClaudeModel(claude=str(_fake_tool(root, "claude", body)), bwrap=shutil.which("bwrap"),
                            claude_home=config, **ASKED)
        tools, schema, config_env, listing, leak, length, told = model.propose("hello world")["reply"].split("|")
        assert (tools, schema, config_env, leak, length, told) == ("empty", "yes", "/home/user/.claude", "no", "11", ASKED["instructions"])
        assert listing.split() == ["/home:", "user", "/home/user:", ".claude"], listing


def test_claude_failures_are_classified():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        config = root / "claude-config"
        config.mkdir()
        logged_out = ClaudeModel(claude="/nonexistent", bwrap=shutil.which("bwrap"), claude_home=config, **ASKED)
        try:
            logged_out.propose("x")
        except Refused as error:
            assert error.code == "model_not_logged_in"
        else:
            raise AssertionError("missing credentials must not call Claude")
        (config / ".credentials.json").write_text("{}", encoding="utf-8")
        cases = {
            "model_usage_limit": 'echo \'{"type":"result","is_error":true,"result":"You have hit your limit · resets 3am (Europe/Paris)"}\'; exit 1',
            "model_not_logged_in": 'echo \'{"type":"result","is_error":true,"result":"Not logged in · Please run /login"}\'; exit 1',
            "model_invalid_output": 'echo \'{"type":"result","is_error":false,"result":"text","structured_output":null}\'',
        }
        for code, body in cases.items():
            folder = root / code
            folder.mkdir()
            model = ClaudeModel(claude=str(_fake_tool(folder, "claude", body)), bwrap=shutil.which("bwrap"),
                                claude_home=config, **ASKED)
            try:
                model.propose("x")
            except Refused as error:
                assert error.code == code, (code, error)
                if code == "model_usage_limit":
                    assert error.detail == "resets 3am (Europe/Paris)", error.detail
            else:
                raise AssertionError(code)


def test_a_question_goes_to_whom_it_is_put_with_the_same_words():
    question = Question("You are the Council.", {"type": "object"}, seconds=7, nothing="")
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("codex", "claude", "bwrap"):
            _fake_tool(Path(tmp), name, "true")
        with mock.patch.dict(os.environ, PATH=tmp):
            usual, chosen = question.model(), question.model("claude")
    assert type(usual) is CodexModel and type(chosen) is ClaudeModel and usual.model != chosen.model
    for model in (usual, chosen):
        assert (model.instructions, model.schema, model.timeout_seconds) == (question.instructions, question.schema, 7)


def test_a_missing_claude_login_is_known_before_asking():
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ClaudeModel, "claude_home", Path(tmp)):
        assert "nix run ~/perseverance-ai" in missing_login("claude") and missing_login("chatgpt") == ""
        (Path(tmp) / ".credentials.json").write_text("{}", encoding="utf-8")
        assert missing_login("claude") == ""


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()

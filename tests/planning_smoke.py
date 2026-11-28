#!/usr/bin/env python3
"""Planning v0: proposal validation, accept-only vault writes, and the Codex sandbox boundary."""
from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

from ai_system.planning import (
    GOALS_NOTE,
    CodexModel,
    PlanningUnavailable,
    TaskProposal,
    create_task,
    validate_proposal,
)
from ai_system.planning_cli import PlanningSession, parse_selection, run
from ai_system.tasknotes_reader import read_tasknotes_snapshot
from tasknotes_reader_smoke import digest, empty_vault, task

NOW = int(datetime(2026, 11, 28, 8, 0, tzinfo=timezone.utc).timestamp())
TODAY = date(2026, 11, 28)


def item(title="Write intro paragraph", scheduled="2026-11-28T10:00", estimate=45, **kw):
    return {"title": title, "scheduled": scheduled, "time_estimate_minutes": estimate,
            "priority": "normal", "project": "Thesis", "why": "Moves the thesis goal.", **kw}


class FakeModel:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.prompts: list[str] = []

    def propose(self, prompt):
        self.prompts.append(prompt)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def session(vault, model):
    return PlanningSession(vault=vault, model=model, timezone_name="UTC", clock=lambda: NOW)


def scripted(*answers):
    queue = list(answers)

    def ask(_prompt):
        if not queue:
            raise EOFError
        return queue.pop(0)
    return ask


def test_validation_keeps_only_safe_bounded_new_tasks():
    raw = {"reply": "ok", "goals_note": "# Goals\n- ship #task", "tasks": [
        item(), item("Existing one"), item("../escape"), item("Tag #task"), item("x" * 121),
        item("Too far", scheduled="2027-01-30"), item("Past", scheduled="2026-11-27"),
        item("Bad time", scheduled="tomorrow 9am"), item("Huge", estimate=900), item("Bool", estimate=True),
        item("write intro PARAGRAPH"), item("Backlog item", scheduled=None, estimate=None, project="a/b"),
    ]}
    proposal = validate_proposal(raw, today=TODAY, existing_titles={"Existing one"})
    assert [t.title for t in proposal.tasks] == ["Write intro paragraph", "Backlog item"], proposal
    assert proposal.tasks[1].project is None
    assert proposal.goals_note is None and len(proposal.rejected) == 11, proposal.rejected
    many = validate_proposal({"reply": "", "goals_note": None,
                              "tasks": [item(f"Task {n}") for n in range(20)]}, today=TODAY, existing_titles=set())
    assert len(many.tasks) == 12
    try:
        validate_proposal({"tasks": []}, today=TODAY, existing_titles=set())
    except PlanningUnavailable as error:
        assert error.code == "model_invalid_output"
    else:
        raise AssertionError("reply is required")


def test_selection_parsing():
    assert parse_selection("a", 3) == {1, 2, 3}
    assert parse_selection("1, 3 7 x", 3) == {1, 3}
    assert parse_selection("", 3) == set()


def test_intake_writes_only_what_the_user_accepts_and_reader_sees_it():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        (vault / "Notes").mkdir()
        (vault / "Notes" / "personal.md").write_text("untouched\n", encoding="utf-8")
        model = FakeModel(
            {"reply": "What matters most to you this year?", "goals_note": None, "tasks": []},
            {"reply": "Here is a first draft.", "goals_note": "# Goals\n\n## Thesis\nFinish by March.\n",
             "tasks": [item(), item("Email supervisor", scheduled="2026-11-28", estimate=10)]},
            {"reply": "Noted.", "goals_note": None, "tasks": []},
        )
        s = session(vault, model)
        code = run(s, ask=scripted("Finish my thesis", "y", "1", "thanks", "/quit"), show=lambda _: None)
        assert code == 0 and s.mode == "intake"
        assert "Goals note\n(none yet)" in model.prompts[0]
        assert (vault / GOALS_NOTE).read_text(encoding="utf-8").startswith("# Goals")
        created = vault / "Tasks/Write intro paragraph.md"
        assert created.is_file() and not (vault / "Tasks/Email supervisor.md").exists()
        assert (vault / "Notes/personal.md").read_text(encoding="utf-8") == "untouched\n"
        snapshot = read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert snapshot["complete"], snapshot["warnings"]
        mine = [t for t in snapshot["tasks"] if t["title"] == "Write intro paragraph"]
        assert mine and mine[0]["scheduled"] == "2026-11-28T10:00" and mine[0]["timeEstimate"] == 45, mine
        last = model.prompts[2]
        assert "created task: Write intro paragraph" in last and "declined task: Email supervisor" in last
        assert "Finish by March." in last and "Write intro paragraph | open" in last


def test_declining_everything_changes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        before = digest(vault)
        model = FakeModel({"reply": "Draft.", "goals_note": "# Goals\n", "tasks": [item()]})
        run(session(vault, model), ask=scripted("n", "", "/quit"), show=lambda _: None)
        assert digest(vault) == before


def test_existing_notes_are_never_overwritten():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        path = vault / "Tasks/Write intro paragraph.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("mine\n", encoding="utf-8")
        proposal = TaskProposal("Write intro paragraph", None, None, "none", None, "")
        try:
            create_task(vault, proposal, created=datetime.now(timezone.utc))
        except PlanningUnavailable as error:
            assert error.code == "task_exists"
        assert path.read_text(encoding="utf-8") == "mine\n"


def test_goals_note_edited_during_conversation_is_not_replaced():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        (vault / "Perseverance").mkdir()
        (vault / GOALS_NOTE).write_text("# Mine\n", encoding="utf-8")
        s = session(vault, FakeModel({"reply": "Update?", "goals_note": "# Replaced\n", "tasks": []}))
        proposal = s.turn("plan my week")
        (vault / GOALS_NOTE).write_text("# Mine, edited\n", encoding="utf-8")
        outcome = s.apply(proposal, accept_goals=True, task_numbers=set())
        assert outcome == ["could not save goals note: goals_note_changed"]
        assert (vault / GOALS_NOTE).read_text(encoding="utf-8") == "# Mine, edited\n"
        assert s.mode == "morning"


def test_model_failure_keeps_history_and_vault_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        before = digest(vault)
        model = FakeModel(PlanningUnavailable("model_usage_limit", "try again at 2:15 AM"))
        lines = []
        assert run(session(vault, model), ask=scripted("hi"), show=lines.append) == 3
        assert any("model_usage_limit" in line for line in lines) and digest(vault) == before
        s = session(vault, FakeModel(PlanningUnavailable("model_network_error")))
        try:
            s.turn("hello")
        except PlanningUnavailable:
            pass
        assert s.history == []


def _fake_codex(folder: Path, body: str) -> Path:
    bash = os.path.realpath(shutil.which("bash"))
    script = folder / "codex"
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
        model = CodexModel(codex=str(_fake_codex(root, body)), bwrap=shutil.which("bwrap"), codex_home=home)
        reply = model.propose("hello world")["reply"]
        listing, schema, leak, length = reply.split("|")
        assert schema == "yes" and length == "11", reply
        assert leak == "no", "temp folder outside the sandbox must be hidden"
        assert listing.split() == ["/home:", "user", "/home/user:", ".codex", "/work:", "schema.json"], listing


def test_codex_failures_are_classified_without_raw_logs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "codex-home"
        home.mkdir()
        cases = {
            "model_usage_limit": "echo \"ERROR: You've hit your usage limit. Upgrade. or try again at Nov 29th, 2026 2:15 AM.\" >&2; exit 1",
            "model_not_logged_in": "echo 'Not logged in' >&2; exit 1",
            "model_invalid_output": 'for a in "$@"; do [ "$p" = "-o" ] && echo "{not json" > "$a"; p="$a"; done',
        }
        for code, body in cases.items():
            folder = root / code
            folder.mkdir()
            model = CodexModel(codex=str(_fake_codex(folder, body)), bwrap=shutil.which("bwrap"), codex_home=home)
            try:
                model.propose("x")
            except PlanningUnavailable as error:
                assert error.code == code, (code, error)
                if code == "model_usage_limit":
                    assert "2:15 AM" in error.detail
            else:
                raise AssertionError(code)
        missing = CodexModel(codex="/nonexistent", bwrap=shutil.which("bwrap"), codex_home=root / "absent")
        try:
            missing.propose("x")
        except PlanningUnavailable as error:
            assert error.code == "model_not_logged_in"


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

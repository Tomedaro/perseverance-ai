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
from zoneinfo import ZoneInfo

from ai_system import planning_cli
from ai_system.files import Refused
from ai_system.goals import GOALS_NOTE
from ai_system.kits import DesktopApp, Kit, Step, load_kits
from ai_system.model import ClaudeModel, CodexModel
from ai_system.planning import ModelChoice, Proposal, list_models, validate_proposal
from ai_system.planning_cli import PlanningSession, parse_selection, run
from ai_system.planning_cli import main as planning_main
from ai_system.tasknotes_reader import read_snapshot
from ai_system.tasks import TaskProposal, create_task
from tasknotes_reader_smoke import digest, empty_vault, task

NOW = datetime(2026, 11, 28, 8, 0, tzinfo=ZoneInfo("UTC"))
TODAY = date(2026, 11, 28)


def item(title="Write intro paragraph", scheduled="2026-11-28T10:00", estimate=45, **kw):
    return {"title": title, "scheduled": scheduled, "time_estimate_minutes": estimate,
            "priority": "normal", "project": "Thesis", "why": "Moves the thesis goal.", **kw}


class Script:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts: list[str] = []
        self.used: list[tuple[str, str | None]] = []


class FakeModel:
    """Stands in for one provider backend; backends of one test share a script."""

    def __init__(self, *responses, provider="codex", script=None, model=None):
        self.script = script or Script(responses)
        self.provider = provider
        self.model = model

    @property
    def prompts(self):
        return self.script.prompts

    @property
    def used(self):
        return self.script.used

    def with_model(self, slug):
        return FakeModel(provider=self.provider, script=self.script, model=slug)

    def propose(self, prompt):
        self.script.prompts.append(prompt)
        self.script.used.append((self.provider, self.model))
        response = self.script.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


MODELS = [ModelChoice("codex", "big", "Big", "deep"), ModelChoice("codex", "small", "Small", "fast"),
          ModelChoice("claude", "sonnet", "Claude Sonnet", "")]


def two_providers(*responses):
    codex = FakeModel(*responses)
    return codex, {"codex": codex, "claude": FakeModel(provider="claude", script=codex.script)}


def _no_reads():
    """Make any vault, reader or ActivityWatch access during a test fail loudly."""
    def refuse(*_a, **_k):
        raise AssertionError("read before the first message")
    saved = {name: getattr(planning_cli, name)
             for name in ("read_goals_note", "read_snapshot", "activity_state")}
    for name in saved:
        setattr(planning_cli, name, refuse)
    return saved


def _restore(saved):
    for name, value in saved.items():
        setattr(planning_cli, name, value)


def test_start_and_quit_reads_and_sends_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        before = digest(vault)
        model, backends = two_providers()
        for answers in (("", "/quit"), ()):  # explicit quit, and end of input
            s = session(vault, backends["claude"].with_model("sonnet"), backends)
            s.log_path = Path(tmp) / "session.jsonl"
            s.activitywatch = object()  # any use would fail
            lines = []
            saved = _no_reads()
            try:
                assert run(s, models=MODELS, ask=scripted(*answers), show=lines.append) == 0
            finally:
                _restore(saved)
            assert model.used == [] and not s.log_path.exists() and digest(vault) == before
            assert lines[0] == "Perseverance planning · Claude Sonnet · /model changes it · /quit leaves", lines
            assert not any(" ChatGPT / Codex" == line or "Big — deep" in line for line in lines), lines


def test_opening_line_is_local_and_never_a_review():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        openings = {}
        for label, hour, goals in (("intake", 19, False), ("morning", 9, True), ("evening", 19, True)):
            if goals:
                (vault / "Perseverance").mkdir(exist_ok=True)
                (vault / GOALS_NOTE).write_text("# Goals\n", encoding="utf-8")
            s = session(vault, FakeModel())
            s.clock = lambda h=hour: datetime(2026, 11, 28, h, 0, tzinfo=timezone.utc).timestamp()
            lines = []
            run(s, ask=scripted("/quit"), show=lines.append)
            openings[label] = lines[1].strip()
        assert openings == {
            "intake": "What would you like to be able to do a few months from now?",
            "morning": 'What do you want from today? A time budget helps, e.g. "40 minutes around lunch".',
            "evening": "What would you like to plan?"}, openings
        assert not any("helped or got in the way" in text for text in openings.values())


def test_first_model_call_carries_the_request_and_the_design_guidance():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        (vault / "Perseverance").mkdir()
        (vault / GOALS_NOTE).write_text("# Goals\n", encoding="utf-8")
        model = FakeModel({"reply": "Ok.", "goals_note": None, "tasks": []})
        s = session(vault, model)
        s.clock = lambda: datetime(2026, 11, 28, 19, 0, tzinfo=timezone.utc).timestamp()
        run(s, ask=scripted("", "Forty minutes around lunch tomorrow", "/quit"), show=lambda _: None)
        assert len(model.prompts) == 1
        prompt = model.prompts[0]
        assert prompt.rstrip().endswith("USER: Forty minutes around lunch tomorrow\n\nRespond to the latest USER "
                                        "message."), prompt[-200:]
        for sentence in ("Use the user's explicit request as the purpose of this turn. Time of day\nis a hint.",
                         "Ask at most one question, only when its answer changes the plan.",
                         "For an ordinary day propose one or two genuinely new actions at most unless\nthe user "
                         "asks for more.",
                         "It is legitimate to stop.",
                         "On refusal, end briefly with goals_note null and tasks empty.",
                         "Time of day: evening"):
            assert sentence in prompt, sentence
        for gone in ("helped or got in the way", "Mode:", "Ask at most two questions", "open the conversation"):
            assert gone not in prompt, gone


def test_model_list_only_on_request_and_the_choice_is_remembered():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        model, backends = two_providers({"reply": "Ok", "goals_note": None, "tasks": []})
        s = session(vault, backends["codex"].with_model("big"), backends)
        remembered = []
        s.on_model_change = remembered.append
        lines = []
        code = run(s, models=MODELS, ask=scripted("/model", "3", "hello", "/quit"), show=lines.append)
        assert code == 0 and model.used == [("claude", "sonnet")], model.used
        assert [m.slug for m in remembered] == ["sonnet"]
        assert lines[0].startswith("Perseverance planning · Big ·") and " Claude" in lines


def test_usage_limit_offers_another_model_and_resends_the_same_message():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        before = digest(vault)
        model, backends = two_providers(Refused("model_usage_limit", "try again at 2:15 AM"),
                                        Refused("model_not_logged_in", "run login"),
                                        {"reply": "Answer", "goals_note": None, "tasks": []})
        lines = []
        s = session(vault, backends["codex"].with_model("big"), backends)
        code = run(s, models=MODELS, ask=scripted("plan my day", "3", "2", "/quit"), show=lines.append)
        assert code == 0
        assert model.used == [("codex", "big"), ("claude", "sonnet"), ("codex", "small")], model.used
        assert model.prompts[2].count("USER: plan my day") == 1
        assert any("out of usage (try again at 2:15 AM)" in line for line in lines)
        assert any("Not signed in for this model (run login)" in line for line in lines)
        assert any("Big  (limit reached)" in line for line in lines)
        assert digest(vault) == before
        stop = FakeModel(Refused("model_usage_limit"))
        assert run(session(vault, stop), models=MODELS, ask=scripted("hello", ""), show=lambda _: None) == 3


def test_replies_and_tasks_wrap_at_word_boundaries():
    reply = ("The figures block the final reply, so draft the question to the landlord now and leave the "
             "rest until they arrive tomorrow afternoon.")
    proposal = Proposal(reply=reply, goals_note=None, tasks=[TaskProposal(
        "Draft the question about the missing rent figures", "2026-11-28", 15, "normal", "Housing",
        "Unblocks the reply to the landlord before the deadline.")], rejected=[])
    lines = []
    with tempfile.TemporaryDirectory() as tmp:
        s = session(empty_vault(Path(tmp) / "vault"), FakeModel())
        planning_cli.present(s, proposal, ask=lambda _p: "", show=lines.append, width=40)
    printed = "\n".join(lines).splitlines()
    assert all(len(line) <= 40 for line in printed), printed
    words = " ".join(printed).split()
    for text in (reply, proposal.tasks[0].title, proposal.tasks[0].why):
        assert " ".join(text.split()) in " ".join(words), text


def test_start_kit_is_shown_resolved_and_saved_only_on_yes():
    apps = {"anki.desktop": DesktopApp("anki.desktop", "Anki"),
            "chatgpt.desktop": DesktopApp("chatgpt.desktop", "ChatGPT")}
    asked = "For French speaking open Anki and https://chatgpt.com/g/g-p-1/project in ChatGPT"
    kit = {"project": "French speaking", "steps": [
        {"kind": "app", "value": "Anki", "heading": None, "via": None},
        {"kind": "link", "value": "https://chatgpt.com/g/g-p-1/project", "heading": None, "via": "ChatGPT"},
        {"kind": "app", "value": "Telegram", "heading": None, "via": None}]}
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        task(vault, "Describe your job", extra='projects:\n  - "French speaking"\n')
        state = Path(tmp) / "state"
        for answer, saved in (("n", False), ("y", True)):
            model = FakeModel({"reply": "Here it is.", "goals_note": None, "tasks": [], "start_kit": kit},
                              {"reply": "Ok.", "goals_note": None, "tasks": [], "start_kit": None})
            s = session(vault, model)
            s.kit_dir, s.apps = state, lambda: apps
            lines = []
            run(s, ask=scripted(asked, answer, "and now?", "/quit"), show=lines.append, width=200)
            text = "\n".join(lines)
            assert "Proposed Start kit for French speaking:" in text and "App    Anki (anki.desktop)" in text
            assert "Link   https://chatgpt.com/g/g-p-1/project (opens in ChatGPT, chatgpt.desktop)" in text
            assert "Start will appear on 1 task(s) with project French speaking." in text, text
            assert "(ignored invalid suggestion: start kit: no single installed app named in your message: " \
                   "Telegram)" in text, text
            assert ("saved Start kit: French speaking" if saved else "declined Start kit: French speaking") in text
            assert (state / "kits.json").exists() is saved
            assert "French speaking" not in model.prompts[0].split("## Conversation so far")[0], "no kit, no name"
        assert stat.S_IMODE((state / "kits.json").stat().st_mode) == 0o600
        assert [s.target for s in load_kits(state)["french speaking"].steps] == [
            "anki.desktop", "https://chatgpt.com/g/g-p-1/project"]
        model = FakeModel({"reply": "Ok.", "goals_note": None, "tasks": [], "start_kit": None})
        s = session(vault, model)
        s.kit_dir = state
        run(s, ask=scripted("plan French", "/quit"), show=lambda _: None)
        context = model.prompts[0].split("## Conversation so far")[0]
        assert "## Projects that already have a Start kit\n- French speaking" in context
        assert "chatgpt.com" not in context and "anki.desktop" not in context


def test_kit_for_an_unused_project_name_says_which_projects_exist():
    kit = Kit(("French speaking",), (Step("app", "anki.desktop", "Anki"),))
    tasks = [{"title": "a", "path": "a.md", "projects": ["French"]}, {"title": "b", "path": "b.md", "projects": ["Anki Recovery"]},
             {"title": "c", "path": "c.md", "projects": ["Old"], "archived": True}]
    assert planning_cli._kit_reach(kit, tasks) == \
        "No task uses project French speaking yet. Projects in use: Anki Recovery, French."
    assert planning_cli._kit_reach(Kit(("french",), kit.steps), tasks) == \
        "Start will appear on 1 task(s) with project french."


def test_model_list_comes_from_codex_cache_listing_only():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        (home / "models_cache.json").write_text(json.dumps({"models": [
            {"slug": "b", "display_name": "B", "visibility": "list", "priority": 2, "description": "x\ny"},
            {"slug": "hidden", "visibility": "hide", "priority": 0},
            {"slug": "bad slug;rm", "visibility": "list", "priority": 0},
            {"slug": "a", "display_name": "A", "visibility": "list", "priority": 1},
        ]}), encoding="utf-8")
        assert list_models(home) == [ModelChoice("codex", "a", "A", ""), ModelChoice("codex", "b", "B", "x y")]
        assert list_models(home / "missing") == []


def session(vault, model, backends=None):
    return PlanningSession(vault=vault, model=model, timezone_name="UTC", clock=NOW.timestamp,
                           backends=backends or {model.provider: model})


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
    except Refused as error:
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
            {"reply": "Here is a first draft.", "goals_note": "# Goals\n\n## Thesis\nFinish by March.\n",
             "tasks": [item(), item("Email supervisor", scheduled="2026-11-28", estimate=10)]},
            {"reply": "Noted.", "goals_note": None, "tasks": []},
        )
        s = session(vault, model)
        code = run(s, ask=scripted("Finish my thesis", "y", "1", "thanks", "/quit"), show=lambda _: None)
        assert code == 0 and s.mode == "intake"
        assert "Goals note\n(none yet)" in model.prompts[0] and "USER: Finish my thesis" in model.prompts[0]
        assert "No goals note yet" in model.prompts[0]
        assert (vault / GOALS_NOTE).read_text(encoding="utf-8").startswith("# Goals")
        created = vault / "Tasks/Write intro paragraph.md"
        assert created.is_file() and not (vault / "Tasks/Email supervisor.md").exists()
        assert (vault / "Notes/personal.md").read_text(encoding="utf-8") == "untouched\n"
        snapshot = read_snapshot(vault, NOW)
        assert snapshot["complete"], snapshot["warnings"]
        mine = [t for t in snapshot["tasks"] if t["title"] == "Write intro paragraph"]
        assert mine and mine[0]["scheduled"] == "2026-11-28T10:00" and mine[0]["timeEstimate"] == 45, mine
        last = model.prompts[1]
        assert "created task: Write intro paragraph" in last and "declined task: Email supervisor" in last
        assert "Finish by March." in last and "Write intro paragraph | open" in last


def test_declining_everything_changes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        before = digest(vault)
        model = FakeModel({"reply": "Draft.", "goals_note": "# Goals\n", "tasks": [item()]})
        run(session(vault, model), ask=scripted("plan my week", "n", "", "/quit"), show=lambda _: None)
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
        except Refused as error:
            assert error.code == "task_exists"
        assert path.read_text(encoding="utf-8") == "mine\n"


def test_a_saved_goals_note_keeps_its_permissions():
    with tempfile.TemporaryDirectory() as tmp:
        vault = empty_vault(Path(tmp) / "vault")
        note = vault / GOALS_NOTE
        note.parent.mkdir()
        note.write_text("# Mine\n", encoding="utf-8")
        note.chmod(0o640)
        s = session(vault, FakeModel({"reply": "Update?", "goals_note": "# New\n", "tasks": []}))
        s.apply(s.turn("change it"), accept_goals=True, task_numbers=set())
        assert (note.read_text(encoding="utf-8"), stat.S_IMODE(note.stat().st_mode)) == ("# New\n", 0o640)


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
        model = FakeModel(Refused("model_usage_limit", "try again at 2:15 AM"))
        lines = []
        assert run(session(vault, model), ask=scripted("hi"), show=lines.append) == 3
        assert any("out of usage (try again at 2:15 AM)" in line for line in lines) and digest(vault) == before
        s = session(vault, FakeModel(Refused("model_network_error")))
        try:
            s.turn("hello")
        except Refused:
            pass
        assert s.history == []


def _fake_tool(folder: Path, name: str, body: str) -> Path:
    bash = os.path.realpath(shutil.which("bash"))
    script = folder / name
    script.write_text(f"#!{bash}\n{body}\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


def _fake_codex(folder: Path, body: str) -> Path:
    return _fake_tool(folder, "codex", body)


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
            "model_unavailable": "echo 'error: The model gpt-x does not exist or you do not have access' >&2; exit 1",
        }
        for code, body in cases.items():
            folder = root / code
            folder.mkdir()
            model = CodexModel(codex=str(_fake_codex(folder, body)), bwrap=shutil.which("bwrap"), codex_home=home)
            try:
                model.propose("x")
            except Refused as error:
                assert error.code == code, (code, error)
                if code == "model_usage_limit":
                    assert "2:15 AM" in error.detail
            else:
                raise AssertionError(code)
        missing = CodexModel(codex="/nonexistent", bwrap=shutil.which("bwrap"), codex_home=root / "absent")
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
            '[ "$prev" = "--json-schema" ] && schema=yes; prev="$a"; done\n'
            'listing=$(ls -A /home /home/user | tr "\\n" " ")\n'
            f'test -e {root}/private.md && leak=yes || leak=no\n'
            'printf \'{"type":"result","is_error":false,"result":"","structured_output":'
            '{"reply":"%s|%s|%s|%s|%s|%s","goals_note":null,"tasks":[]}}\' '
            '"$tools" "$schema" "$CLAUDE_CONFIG_DIR" "$listing" "$leak" "${#prompt}"'
        )
        model = ClaudeModel(claude=str(_fake_tool(root, "claude", body)), bwrap=shutil.which("bwrap"),
                            config_dir=config).with_model("opus")
        tools, schema, config_env, listing, leak, length = model.propose("hello world")["reply"].split("|")
        assert (tools, schema, config_env, leak, length) == ("empty", "yes", "/home/user/.claude", "no", "11")
        assert listing.split() == ["/home:", "user", "/home/user:", ".claude"], listing


def test_claude_failures_are_classified():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        config = root / "claude-config"
        config.mkdir()
        logged_out = ClaudeModel(claude="/nonexistent", bwrap=shutil.which("bwrap"), config_dir=config)
        try:
            logged_out.propose("x")
        except Refused as error:
            assert error.code == "model_not_logged_in" and "--login-claude" in error.detail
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
                                config_dir=config)
            try:
                model.propose("x")
            except Refused as error:
                assert error.code == code, (code, error)
                if code == "model_usage_limit":
                    assert error.detail == "resets 3am (Europe/Paris)", error.detail
            else:
                raise AssertionError(code)


def test_login_claude_runs_claude_auth_with_the_planner_config_dir():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        record = root / "args"
        claude = _fake_tool(root, "claude", f'echo "$CLAUDE_CONFIG_DIR $*" > {record}')
        config = root / "claude-config"
        env = {"PERSEVERANCE_CLAUDE": str(claude), "PERSEVERANCE_CLAUDE_CONFIG": str(config)}
        saved = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        try:
            assert planning_main(["--login-claude"]) == 0
        finally:
            for key, value in saved.items():
                os.environ.pop(key) if value is None else os.environ.__setitem__(key, value)
        assert record.read_text(encoding="utf-8").split() == [str(config), "auth", "login", "--claudeai"]
        assert config.is_dir()


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

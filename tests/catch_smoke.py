#!/usr/bin/env python3
"""Catch engine (change 0018): storage, answers, privacy and failure cases, with a scripted model."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from ai_system import catch
from ai_system.planning import CodexModel, PlanningUnavailable

GOOD = {"lead": "Say « j’ai bien mangé ».", "why": "It is what people say."}


class Model:
    def __init__(self, *replies):
        self.replies, self.asked, self.before = list(replies), [], lambda text: None

    def propose(self, prompt):
        self.asked.append(prompt)
        self.before(prompt)
        reply = self.replies.pop(0) if self.replies else GOOD
        if isinstance(reply, BaseException):
            raise reply
        return reply


class Catch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.vault = self.tmp / "vault"
        (self.vault / "Perseverance").mkdir(parents=True)
        (self.vault / "Perseverance/Goals.md").write_text("PRIVATE GOALS")
        self.store, self.state = catch.Store(self.vault), catch.State(self.tmp / "state")
        self.errors = io.StringIO()
        redirect = contextlib.redirect_stderr(self.errors)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def phone(self, text="Why?", *, private=False, minutes=0, id=None, **extra):
        id = id or str(uuid.uuid4())
        folder = self.store.root / "thoughts"
        folder.mkdir(parents=True, exist_ok=True)
        at = (datetime.now().astimezone() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        (folder / f"{id}.json").write_text(json.dumps({"schema_version": "catch_thought.v1", "id": id, "device": "phone",
                                                       "created_at": at, "private": private, "text": text, **extra}))
        return id

    def phone_mark(self, id, kind):
        (self.store.root / "marks").mkdir(parents=True, exist_ok=True)
        (self.store.root / "marks" / f"{id}.phone.{kind}").touch()

    def answer(self, model):
        return catch.answer_waiting(self.store, self.state, model)

    def view(self):
        return catch.view(self.store, self.state)

    def files(self):
        return sorted(str(p.relative_to(self.store.root)) for p in self.store.root.rglob("*") if p.is_file())

    def cli(self, *args, text=""):
        out = io.StringIO()
        with mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.tmp / "xdg")), mock.patch("sys.stdin", io.StringIO(text)), \
                contextlib.redirect_stdout(out):
            code = catch.main(["--vault", str(self.vault), *args])
        return code, json.loads(out.getvalue())

    def test_days_offline_then_everything_is_answered_oldest_first(self):
        for days in (1, 3, 2):
            self.phone(f"day {days}", minutes=days * 1440)
        model = Model()
        self.assertEqual(self.answer(model), 3)
        self.assertEqual(model.asked, ["day 3", "day 2", "day 1"])
        self.assertEqual([r["text"] for r in self.view()["rows"]], ["day 1", "day 2", "day 3"])
        self.assertEqual({r["state"] for r in self.view()["rows"]}, {"ready"})
        self.assertEqual(self.answer(model), 0)
        self.assertEqual(len(model.asked), 3)

    def test_private_or_unclear_privacy_never_reaches_the_model(self):
        self.phone("secret", private=True)
        self.phone("also secret", private="false")
        self.store.add("laptop secret", True)
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, [])
        self.assertEqual({r["state"] for r in self.view()["earlier"]}, {"private"})

    def test_only_the_text_is_sent_and_never_logged(self):
        self.phone("just this text")
        model = Model(PlanningUnavailable("model_failed", "x"))
        self.answer(model)
        self.assertEqual(model.asked, ["just this text"])
        kept = self.errors.getvalue() + "".join(p.read_text() for p in (self.tmp / "state").iterdir())
        self.assertNotIn("this text", kept)

    def test_partial_duplicate_and_foreign_files_are_ignored(self):
        id = self.phone("real")
        thoughts = self.store.root / "thoughts"
        whole = (thoughts / f"{id}.json").read_text()
        (thoughts / f"{uuid.uuid4()}.json").write_text(whole[:40])
        (thoughts / f"{uuid.uuid4()}.json").write_text(whole)  # another file's content
        (thoughts / f"{id}.sync-conflict-20261226-200000-ABCDEFG.json").write_text(whole)
        (thoughts / f".syncthing.{id}.json.tmp").write_text(whole)
        (thoughts / f"{uuid.uuid4()}.json").symlink_to(self.vault / "Perseverance/Goals.md")
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, ["real"])
        self.assertEqual(len(self.view()["rows"]), 1)

    def test_deleted_during_an_answer_and_brought_back_by_sync(self):
        id = self.phone("gone soon")
        original = (self.store.root / f"thoughts/{id}.json").read_text()
        model = Model()
        model.before = lambda text: self.phone_mark(id, "deleted")
        self.answer(model)
        self.assertEqual(self.files(), [f"marks/{id}.phone.deleted"])
        (self.store.root / f"thoughts/{id}.json").write_text(original)
        self.assertEqual(self.view()["rows"] + self.view()["earlier"], [])
        self.answer(model)
        self.assertEqual(self.files(), [f"marks/{id}.phone.deleted"])
        self.assertEqual(len(model.asked), 1)

    def test_crash_leaves_no_half_answer_and_cannot_loop_forever(self):
        id = self.phone()
        for _ in range(catch.MAX_FAILURES):
            with self.assertRaises(KeyboardInterrupt):
                self.answer(Model(KeyboardInterrupt()))
            self.assertEqual(self.files(), [f"thoughts/{id}.json"])
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, [])
        self.assertEqual(self.view()["rows"][0]["state"], "failed")

    def test_bad_answers_are_not_shown_and_retry_works(self):
        id = self.phone("hard")
        bad = [{"lead": "", "why": "x"}, {"lead": "x"}, "text", {"lead": "x" * 301, "why": ""}]
        for reply in bad[:catch.MAX_FAILURES]:
            self.answer(Model(reply))
        self.assertEqual((self.view()["rows"][0]["state"], self.view()["rows"][0]["lead"]), ("failed", ""))
        with self.state.change() as value:
            value["failures"].pop(id)
        self.assertEqual(self.view()["rows"][0]["state"], "waiting")
        self.assertEqual(self.answer(Model(bad[3], GOOD)), 0)  # one try per run
        self.assertEqual(self.answer(Model()), 1)
        self.assertEqual(self.view()["rows"][0]["lead"], GOOD["lead"])

    def test_one_bad_thought_does_not_block_the_next(self):
        self.phone("bad", minutes=5)
        self.phone("good")
        self.assertEqual(self.answer(Model(PlanningUnavailable("model_timeout"))), 1)
        self.assertEqual([r["state"] for r in self.view()["rows"]], ["ready", "waiting"])

    def test_limits_and_lost_connection_stop_without_blaming_the_thought(self):
        self.phone("a")
        self.phone("b")
        for _ in range(5):
            model = Model(PlanningUnavailable("model_usage_limit"))
            self.answer(model)
            self.assertEqual(len(model.asked), 1)
        self.assertEqual({r["state"] for r in self.view()["rows"]}, {"waiting"})
        self.assertIn("limit", self.view()["problem"])
        self.assertEqual(self.state.read()["calls"], 0)
        self.answer(Model())
        self.assertIsNone(self.view()["problem"])

    def test_daily_limit(self):
        for n in range(3):
            self.phone(str(n))
        with mock.patch.object(catch, "DAILY_CALLS", 2):
            self.assertEqual(self.answer(Model()), 2)
            self.assertEqual(self.answer(Model()), 0)
        self.assertIsNotNone(self.view()["problem"])
        with self.state.change() as value:
            value["day"] = "2026-01-01"
        self.assertEqual(self.answer(Model()), 1)

    def test_a_second_run_leaves_it_to_the_first(self):
        self.phone()
        with self.state.lock("catch-answer.lock"):
            model = Model()
            self.assertEqual(self.answer(model), 0)
        self.assertEqual(model.asked, [])

    def test_read_on_either_device(self):
        a, b = self.phone("a"), self.phone("b", minutes=1)
        self.answer(Model())
        self.phone_mark(a, "read")
        self.assertEqual(self.cli("read", b)[1], {"ok": True})
        self.assertEqual([(r["text"], r["state"]) for r in self.view()["earlier"]], [("a", "read"), ("b", "read")])
        self.assertEqual(self.view()["earlier"][0]["lead"], GOOD["lead"])

    def test_commands(self):
        text = "« Ça va ? » \"it's\" 50%off\nВещи 🙂"
        self.assertEqual(self.cli("add", text=f" {text}\n"), (0, {"ok": True}))
        self.assertEqual(self.cli("add", "--private", text="mine"), (0, {"ok": True}))
        for bad in ("  \n", "x" * (catch.MAX_TEXT + 1)):
            self.assertFalse(self.cli("add", text=bad)[1]["ok"])
        view = self.cli("view")[1]
        self.assertEqual([(r["text"], r["from"], r["state"]) for r in view["rows"]], [(text, "laptop", "waiting")])
        self.assertEqual([r["text"] for r in view["earlier"]], ["mine"])
        id = view["rows"][0]["id"]
        self.assertEqual(self.cli("delete", id)[0], 0)
        self.assertEqual(self.cli("delete", id), (1, {"ok": False, "error": "That thought is already gone."}))
        self.assertFalse(self.cli("read", "../../Goals")[1]["ok"])
        self.assertIn(f"marks/{id}.laptop.deleted", self.files())
        self.assertEqual((self.vault / "Perseverance/Goals.md").read_text(), "PRIVATE GOALS")

    def test_codex_gets_the_instructions_and_nothing_else(self):
        tool, home = self.tmp / "codex", self.tmp / "codex-home"
        home.mkdir()
        tool.write_text(f'#!{Path(shutil.which("bash")).resolve()}\n' 'for a in "$@"; do [ "$prev" = -o ] && out="$a"; prev="$a"; done\n'
                        'printf \'{"lead":"%s","why":"%s"}\' "$(cat)" "$(head -c 19 /work/instructions.md) $(ls /work | tr "\\n" " ")" > "$out"\n')
        tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
        model = CodexModel(codex=str(tool), bwrap=shutil.which("bwrap"), codex_home=home, model="m",
                           instructions=catch.INSTRUCTIONS, schema=catch.SCHEMA)
        self.assertEqual(model.propose("only this"), {"lead": "only this", "why": "You are the Council instructions.md schema.json "})
        words = model.argv(self.tmp)
        for needed in ("include_environment_context=false", 'web_search="disabled"', "shell_tool"):
            self.assertIn(needed, words)
        self.assertNotIn("include_environment_context=false", CodexModel(codex=str(tool), bwrap="b").argv(self.tmp))


if __name__ == "__main__":
    unittest.main()

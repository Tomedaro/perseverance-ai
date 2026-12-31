#!/usr/bin/env python3
"""Catch engine (change 0018): storage, answers, privacy and failure cases, with a scripted model."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import stat
import tempfile
import unittest
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from ai_system import catch
from ai_system.files import Refused
from ai_system.model import CodexModel
from ai_system.reminders import planned_days

GOOD = {"lead": "Say « j’ai bien mangé ».", "why": "It is what people say."}


def planned(day="+1", time="", *, sure=True, title="Go to the Chinese church"):
    return {**GOOD, "plan": {"sure": sure, "title": title, "day": day, "time": time}}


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
        return catch.answer_waiting(self.store, self.state, model, lambda url: "")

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
        model = Model(Refused("model_failed", "x"))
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
        self.assertEqual(self.answer(Model(Refused("model_timeout"))), 1)
        self.assertEqual([r["state"] for r in self.view()["rows"]], ["ready", "waiting"])

    def test_limits_and_lost_connection_stop_without_blaming_the_thought(self):
        self.phone("a")
        self.phone("b")
        for _ in range(5):
            model = Model(Refused("model_usage_limit"))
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

    # Plans (change 0019)

    def tasks(self):
        return {p.stem: p.read_text() for p in (self.vault / "TaskNotes/Tasks").glob("*.md")}

    def row(self, id):
        view = self.view()
        return next(r for r in view["rows"] + view["earlier"] if r["id"] == id)

    def plan(self, reply=None, **thought):
        id = self.phone("Go to the Chinese church tomorrow", **thought)
        self.answer(Model(reply or planned()))
        return id

    def in_days(self, n):
        return (datetime.now().date() + timedelta(days=n)).isoformat()

    def test_the_day_counts_from_when_it_was_caught(self):
        saturday = date(2026, 12, 26)
        for said, day in {"+0": "2026-12-26", "+1": "2026-12-27", " Sunday": "2026-12-27", "saturday": "2027-01-02", "+14": "2027-01-09",
                          "12-30": "2026-12-30", "01-03": "2027-01-03", "02-29": "2028-02-29"}.items():
            self.assertEqual(str(catch.resolve_day(said, saturday)), day, said)
        for said in ("", "tomorrow", "13-40", "02-30", "2026-12-27", None, 1):
            self.assertIsNone(catch.resolve_day(said, saturday), said)
        self.assertEqual(catch.resolve_day("+1", date(2027, 2, 28)), date(2027, 3, 1))
        self.assertEqual(catch.resolve_day("+1", date(2027, 3, 27)), date(2027, 3, 28))  # the clocks change that night
        # Caught just before midnight and answered later; also when the phone was in another time zone.
        for at in ("2026-12-26T23:50:00+01:00", "2026-12-26T00:10:00+09:00"):
            self.assertEqual(self.row(self.plan(created_at=at))["plan"]["day"], "2026-12-27")

    def test_a_plan_waits_for_a_press_and_becomes_one_task(self):
        id = self.plan(planned(time="morning"))
        self.phone_mark(id, "read")
        self.assertEqual((self.row(id)["state"], self.row(id)["plan"]["time"]), ("plan", "09:00"))
        self.assertEqual([r["id"] for r in self.view()["rows"]], [id])
        self.assertEqual(self.tasks(), {})
        self.phone_mark(id, f"plan.{self.in_days(2)}T1030")
        self.assertEqual(self.row(id)["state"], "adding")
        self.answer(Model())
        self.assertEqual((list(self.tasks()), planned_days(self.state.folder)), (["Go to the Chinese church"], [self.in_days(2)]))
        self.assertIn(f'scheduled: "{self.in_days(2)}T10:30"', self.tasks()["Go to the Chinese church"])
        row = self.row(id)
        self.assertEqual((row["state"], row["task"]["scheduled"]), ("added", f"{self.in_days(2)}T10:30"))
        self.assertTrue(row["task"]["uri"].endswith("file=TaskNotes%2FTasks%2FGo%20to%20the%20Chinese%20church"))
        # Pressed again, on both devices, with other choices.
        self.phone_mark(id, "plan.someday")
        self.assertEqual(self.cli("plan", id, self.in_days(3))[0], 0)
        self.answer(Model())
        self.assertEqual(len(self.tasks()), 1)

    def test_a_late_request_keeps_its_day(self):
        id = self.plan(minutes=3 * 1440)
        self.phone_mark(id, f"plan.{self.in_days(-2)}")
        self.answer(Model())
        self.assertIn(f'scheduled: "{self.in_days(-2)}"', self.tasks()["Go to the Chinese church"])

    def test_a_passed_day_is_never_moved(self):
        id = self.plan(minutes=3 * 1440)
        self.assertEqual((self.row(id)["state"], self.row(id)["plan"]["day"]), ("plan", self.in_days(-2)))
        self.assertEqual(self.cli("plan", id, self.in_days(-2))[1]["error"], "That day has passed. Pick another one.")
        for bad in ("2026-02-30", "tomorrow", "2026-12-27T2560", "../x"):
            self.assertFalse(self.cli("plan", id, bad)[1]["ok"], bad)
        self.assertEqual((self.tasks(), self.row(id)["state"]), ({}, "plan"))
        self.assertEqual(self.cli("plan", id, "someday")[0], 0)
        self.assertNotIn("scheduled", self.tasks()["Go to the Chinese church"])

    def test_a_taken_title_is_reported_and_the_note_untouched(self):
        note = self.vault / "TaskNotes/Tasks/Go to the Chinese church.md"
        note.parent.mkdir(parents=True)
        note.write_text("mine")
        id, day = self.plan(), self.in_days(1)
        self.assertIn("already have a task", self.cli("plan", id, day)[1]["error"])
        self.assertEqual((self.row(id)["state"], self.row(id)["clash"]), ("plan", "Go to the Chinese church"))
        self.phone_mark(id, f"plan.{day}.new")
        self.answer(Model())
        self.assertEqual(self.row(id)["state"], "added")
        self.assertEqual((note.read_text(), len(self.tasks())), ("mine", 2))
        self.assertIn(f"Go to the Chinese church {date.fromisoformat(day):%-d %b}", self.tasks())

    def test_a_crash_on_either_side_of_the_task_makes_one_task(self):
        real = catch.create_task
        for before in (True, False):
            id = self.plan(planned(title=f"Task {before}"))
            self.phone_mark(id, f"plan.{self.in_days(1)}")

            def crash(*args, **kw):
                if not before:
                    real(*args, **kw)
                raise KeyboardInterrupt
            with mock.patch.object(catch, "create_task", crash), self.assertRaises(KeyboardInterrupt):
                self.answer(Model())
            self.assertEqual(self.row(id)["state"], "adding")
            self.answer(Model())
            self.assertEqual(self.row(id)["state"], "added")
        self.assertEqual(sorted(self.tasks()), ["Task False", "Task True"])

    # Finding

    URL = "https://example.invalid/tools?ref=a#part"

    def find(self, words="", **more):
        return catch.find(self.store, self.state, words, **more)

    def test_a_bare_link_waits_until_he_asks(self):
        bare = [self.phone(text, minutes=m) for text, m in ((self.URL, 3), (f"  {self.URL}\nhttp://b.example/?key=SECRET ", 4), (self.URL, 3 * 1440))]
        self.phone(f"Is this good? {self.URL}", minutes=1)
        self.phone("example.invalid", minutes=2)
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, ["example.invalid", f"Is this good? {self.URL}"])
        view = self.view()
        self.assertEqual(([r["state"] for r in view["rows"]], [r["id"] for r in view["earlier"]]), (["ready", "ready", "link", "link"], [bare[2]]))
        self.assertEqual(self.find("ref=a#part")["total"], 4)
        self.assertEqual(self.cli("ask", bare[0]), (0, {"ok": True}))
        self.assertEqual({r["state"] for r in self.view()["rows"] if r["id"] == bare[0]}, {"waiting"})
        self.phone_mark(bare[2], "ask")
        self.answer(model)
        self.assertEqual(model.asked[2:], [self.URL, self.URL])  # the old one first; never the one with a key in it
        self.assertEqual([r["state"] for r in self.view()["rows"] if r["id"] in bare], ["ready", "link", "ready"])

    def many(self, count=35):
        """The link and the bare name, caught first; then `count` read ones, seven at each moment, so that a page ends within one."""
        def at(n): return (datetime(2026, 3, 1, 9).astimezone() + timedelta(hours=n)).isoformat(timespec="seconds")
        ids = [self.phone(text, created_at=at(0)) for text in (self.URL, "Anytype")]
        for id in ids:
            self.phone_mark(id, "ask")
        ids += [self.phone(f"Fictional reference {n}", created_at=at(1 + n // 7)) for n in range(count)]
        self.answer(Model())
        for id in ids:
            self.phone_mark(id, "read")
        return ids

    def test_what_left_the_recent_list_is_found_as_it_was_caught(self):
        link, name, *_ = self.many()
        recent = self.view()
        self.assertEqual((recent["rows"], len(recent["earlier"]), recent["earlier_total"]), ([], 30, 37))
        self.assertFalse({link, name} & {r["id"] for r in recent["earlier"]})
        before = self.files()
        for words, id, text in ((self.URL, link, self.URL), ("example.invalid", link, self.URL), ("anyTYPE", name, "Anytype")):
            [row] = self.find(words)["rows"]
            self.assertEqual((row["id"], row["text"], row["state"]), (id, text, "read"))
        self.assertEqual(self.files(), before)  # looking marks nothing, and writes no index
        self.assertEqual(len(self.view()["earlier"]), 30)

    def test_every_page_together_is_everything_once(self):
        ids = self.many(70)
        seen, place, lengths = [], "", []
        while True:
            page = self.find(before=place)
            seen += [r["id"] for r in page["rows"]]
            lengths.append(len(page["rows"]))
            if not (place := page["next"]):
                break
        self.assertEqual((sorted(seen), lengths, page["total"]), (sorted(ids), [30, 30, 12], 72))
        self.assertEqual(seen, [t.id for t in self.store.thoughts()])

    def test_catching_and_deleting_between_pages_moves_nothing(self):
        self.many(70)
        whole = [t.id for t in self.store.thoughts()]
        first = self.find()
        self.phone("caught meanwhile")
        for id in (whole[29], whole[3], whole[40]):  # the last one of the page, one above it, one below
            self.phone_mark(id, "deleted")
        self.assertEqual([r["id"] for r in self.find(before=first["next"])["rows"]], [i for i in whole[30:] if i != whole[40]][:30])

    def test_words_in_any_script_and_in_the_answer(self):
        for text in ("Où acheter du café crème ?", "Ёлка и Чай", "学习中文的应用", "a_b 100% [x] \\d .*"):
            self.phone(text)
        self.answer(Model(*[{**GOOD, "lead": lead} for lead in ("one", "two", "three", "Ask at the bakery")]))
        for words, n in (("cafe OU", 1), ("CRÈME café", 1), ("елка", 1), ("чай ёлка", 1), ("中文", 1), ("应用 学习", 1), ("100% .*", 1), ("\\d", 1),
                         ("a.b", 0), ("cafe чай", 0), ("bakery", 1), ("  ", 4)):
            self.assertEqual(self.find(words)["total"], n, words)

    def test_similar_links_stay_apart(self):
        links = [self.URL, self.URL, "https://example.invalid/tools?ref=b#part", "https://example.invalid/tools?ref=a", "https://EXAMPLE.invalid/tools"]
        ids = [self.phone(link) for link in links]
        self.assertEqual(self.find("example.invalid/tools")["total"], 5)
        self.assertEqual({r["id"] for r in self.find(self.URL)["rows"]}, set(ids[:2]))
        self.assertEqual(sorted(r["text"] for r in self.find()["rows"]), sorted(links))

    def test_private_ones_are_only_counted_until_asked_for(self):
        self.phone("the Anytype password hint", private=True)
        self.phone("Anytype")
        found = self.find("anytype")
        self.assertEqual(([r["text"] for r in found["rows"]], found["total"], found["private"]), (["Anytype"], 1, 1))
        self.assertNotIn("hint", json.dumps(found))
        found = self.find("anytype", private=True)
        self.assertEqual((found["total"], found["private"], {r["state"] for r in found["rows"]}), (2, 0, {"private", "waiting"}))

    def test_waiting_failed_and_late_ones_are_found_and_deleted_ones_never(self):
        failed = self.phone("never answered")
        for _ in range(catch.MAX_FAILURES):
            self.answer(Model(Refused("model_failed")))
        self.phone("on its way", minutes=5)
        self.assertEqual({r["state"] for r in self.find()["rows"]}, {"failed", "waiting"})
        file = self.store.root / f"thoughts/{failed}.json"
        original = file.read_text()
        self.phone_mark(failed, "deleted")
        self.store.purge()
        file.write_text(original)  # a late sync brings it back
        self.assertEqual([r["text"] for r in self.find()["rows"]], ["on its way"])

    def test_nothing_found_is_not_the_same_as_not_readable(self):
        self.assertEqual((self.find()["total"], self.find("x")["unread"]), (0, 0))
        self.phone("real")
        (self.store.root / f"thoughts/{uuid.uuid4()}.json").write_text('{"id":')
        self.assertEqual((self.find("absent")["rows"], self.find("absent")["unread"], self.find("real")["total"]), ([], 1, 1))
        folder = self.store.root / "thoughts"
        folder.chmod(0)
        self.addCleanup(folder.chmod, 0o700)
        for command in ("find", "view"):
            self.assertEqual(self.cli(command, text="{}"), (1, {"ok": False, "error": "Couldn’t reach your notes. Nothing was changed."}))

    def test_finding_asks_nobody_and_an_old_result_cannot_touch_another_thought(self):
        gone, kept = self.phone(self.URL), self.phone("Anytype")
        self.phone("private one", private=True)
        with mock.patch.object(catch, "QUESTION", None), mock.patch("socket.socket.connect", side_effect=AssertionError), \
                mock.patch("subprocess.Popen", side_effect=AssertionError):
            code, found = self.cli("find", text=json.dumps({"words": "ANYTYPE"}))
        self.assertEqual((code, [r["id"] for r in found["rows"]]), (0, [kept]))
        self.assertEqual(self.errors.getvalue(), "")
        self.cli("delete", gone)
        for args in (("read", gone), ("plan", gone, "someday"), ("delete", gone)):
            self.assertEqual(self.cli(*args), (1, {"ok": False, "error": "That thought is already gone."}))
        self.assertEqual([r["id"] for r in self.find()["rows"]], [kept])
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, ["Anytype"])  # as before: only what is not private, once, and only its text

    def test_deleting_a_thought(self):
        added, asked = self.plan(), self.plan(planned(title="Never"))
        self.cli("plan", added, self.in_days(1))
        self.phone_mark(asked, f"plan.{self.in_days(1)}")
        self.phone_mark(asked, "deleted")
        self.cli("delete", added)
        self.answer(Model())
        self.assertEqual(list(self.tasks()), ["Go to the Chinese church"])
        self.assertEqual([f for f in self.files() if not f.startswith("marks/")], [])

    def test_the_answer_to_a_question_waits_for_his_guess(self):
        asked, shown = self.phone("Why is glass clear?", minutes=1), self.phone("Why is the sky blue?", minutes=2)
        self.phone("A shelf over the desk", minutes=3)
        self.answer(Model())
        rows = self.view()["rows"]
        self.assertEqual([(r["asks"], r["lead"] == GOOD["lead"], r["why"] == GOOD["why"]) for r in rows], [(True, False, False)] * 2 + [(False, True, True)])
        self.assertEqual(self.cli("guess", asked, text="  \n")[0], 1)
        self.assertTrue(self.cli("guess", asked, text="It lets the light\nthrough")[1]["ok"])
        self.cli("read", shown)
        rows = {r["id"]: r for r in self.view()["earlier"]}
        self.assertEqual((rows[asked]["asks"], rows[asked]["lead"], rows[asked]["guess"]), (False, GOOD["lead"], {"text": "It lets the light through", "turned": ""}))
        self.assertEqual((rows[shown]["lead"], rows[shown]["guess"]), (GOOD["lead"], None))
        for said, kept in (("partly", "partly"), ("new", "new"), ("new", "")):  # pressed again, it is taken back
            self.cli("turned", asked, said)
            self.assertEqual(next(r for r in self.view()["earlier"] if r["id"] == asked)["guess"]["turned"], kept)
        self.assertEqual(self.cli("turned", shown, "knew")[1], {"ok": False, "error": "There is no guess of yours."})

    def test_a_guess_never_reaches_the_model_and_goes_with_its_thought(self):
        id = self.phone("Why is glass clear?")
        self.answer(Model())
        self.cli("guess", id, text="MY OWN GUESS")
        (self.store.root / f"answers/{id}.json").unlink()
        model = Model()
        self.answer(model)
        self.assertEqual(model.asked, ["Why is glass clear?"])
        self.phone_mark(id, "deleted")
        self.store.purge()
        self.assertEqual(self.files(), [f"marks/{id}.laptop.read", f"marks/{id}.phone.deleted"])

    def test_a_thought_that_is_not_a_plan(self):
        sure, unsure = self.plan(), self.plan(planned(sure=False))
        self.assertEqual(self.row(unsure)["state"], "ready")
        self.assertEqual(self.cli("thought", sure)[0], 0)
        self.assertEqual((self.row(sure)["state"], self.row(sure)["lead"]), ("read", GOOD["lead"]))
        self.assertEqual(self.cli("plan", sure, "someday")[0], 0)  # a change of mind
        remark = self.plan(GOOD)  # he may plan any thought: the task is called what he wrote
        self.assertEqual((self.cli("plan", remark, "someday")[0], self.row(remark)["state"]), (0, "added"))
        secret = self.phone("a secret errand", private=True)
        self.assertEqual(self.cli("plan", secret, "someday")[1]["error"], "There is no plan in that thought.")

    def test_an_unusable_plan_leaves_the_remark(self):
        for raw in ("x", {}, {"title": " ./: "}, {"title": 3}):
            self.assertEqual(self.row(self.plan({**GOOD, "plan": raw}))["state"], "ready")
        plan = self.row(self.plan(planned("soon", "25:99", title="Call: mum / dad?")))["plan"]
        self.assertEqual(plan, {"sure": True, "title": "Call mum dad", "day": "", "time": ""})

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


if __name__ == "__main__":
    unittest.main()

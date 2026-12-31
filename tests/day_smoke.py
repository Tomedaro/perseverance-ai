#!/usr/bin/env python3
"""What a model is asked about a day and told: the real reader, scratch vaults and a scripted model."""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from ai_system import change as changes, day, daybook, goals, home, prepare, resume, tasks
from ai_system.files import Refused, Told
from home_smoke import t
from same_vault import reuse_reads
from tasknotes_reader_smoke import NOW, digest, empty_vault

UTC = ZoneInfo("UTC")
TODAY = date(2026, 11, 28)
FIELDS = {"scheduled": "planned", "timeEstimate": "estimate", "dateModified": "modified"}
GOALS = "# Goals\n## French\n## Finish the thesis\n"


def suggestion(ref="", at="17:00", minutes=30, *, title="", project="", why="It is short."):
    return {"ref": ref, "title": title, "project": project, "at": at, "minutes": minutes, "why": why}


class Model:
    def __init__(self, reply):
        self.reply, self.asked = reply, []

    def propose(self, prompt):
        self.asked.append(prompt)
        if isinstance(self.reply, BaseException):
            raise self.reply
        return self.reply


class Scratch(unittest.TestCase):
    """A scratch vault and private state on Saturday 28 November, 12:15."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.vault = empty_vault(self.tmp / "vault")
        settings = self.vault / ".obsidian/plugins/tasknotes/data.json"
        settings.write_text(json.dumps({**json.loads(settings.read_text()), "fieldMapping": FIELDS}))
        (self.vault / "Perseverance").mkdir()
        (self.vault / "Perseverance/Goals.md").write_text(GOALS)
        self.now = NOW  # Saturday 28 November, 12:15
        self.state, self.home = day.State(self.tmp / "state/day"), self.tmp / "state/home"
        self.errors = io.StringIO()
        redirect = contextlib.redirect_stderr(self.errors)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def text(self, name):
        return (self.vault / f"Tasks/{name}.md").read_text()


class Day(Scratch):
    # What the suggestions are for

    def plan(self, now=None, **asked):
        return day.read_plan(self.vault, asked, now=now or self.now, home_dir=self.home)

    def test_the_day_its_loose_ends_and_the_goals(self):
        t(self.vault, "church", scheduled="2026-11-28T14:00", estimate=90)
        t(self.vault, "someday today", scheduled="2026-11-28")
        t(self.vault, "over", scheduled="2026-11-28T08:00", status="done", completed="2026-11-28")
        t(self.vault, "daily", scheduled="2026-11-20", extra="recurrence: 'FREQ=DAILY'\n")
        t(self.vault, "letter", scheduled="2026-11-26", projects=("Thesis",))
        t(self.vault, "speak", projects=("French",), estimate=5)
        t(self.vault, "spoke", status="done", completed="2026-11-20", projects=("French",))
        t(self.vault, "monday", scheduled="2026-11-30")
        plan = self.plan()
        self.assertEqual({(i["title"], i["at"], i["dur"], i["fixed"]) for i in plan["own"]},
                         {("church", "14:00", 90, False), ("someday today", "", None, False), ("daily", "", None, True)})
        self.assertEqual([(r["title"], r["since"], r["dur"]) for r in plan["loose"]], [("letter", "THU 26 NOV", None), ("speak", None, 5)])
        self.assertEqual([(g["name"], g["projects"], g["days"]) for g in plan["goals"]],
                         [("French", ["French"], 8), ("Finish the thesis", [], None)])
        goals.save_link(self.home, "Finish the thesis", None)
        self.assertEqual([g["name"] for g in self.plan()["goals"]], ["French"])

    def test_late_in_the_evening_it_is_about_tomorrow(self):
        t(self.vault, "church", scheduled="2026-11-29T10:30")
        t(self.vault, "today", scheduled="2026-11-28T09:00")
        t(self.vault, "daily", scheduled="2026-11-20", extra="recurrence: 'FREQ=DAILY'\n")
        plan = self.plan(now=self.now.replace(hour=21, minute=0))
        self.assertEqual((plan["day"], plan["tomorrow"]), ("2026-11-29", True))
        self.assertEqual({i["title"] for i in plan["own"]}, {"church", "daily"})
        self.assertEqual([r["title"] for r in plan["loose"]], ["today"])
        self.assertFalse(self.plan(now=self.now.replace(hour=20, minute=59))["tomorrow"])

    def test_an_incomplete_read_gives_no_suggestions(self):
        (self.vault / "Tasks/broken.md").write_text("---\ntitle: [broken\n---\n")
        with self.assertRaisesRegex(Told, "full plan"):
            self.plan()

    # Drafting

    def draft(self, *suggestions, say="Two things.", finished=(), **asked):
        model = Model({"say": say, "suggestions": list(suggestions), "finished": list(finished)})
        return day.draft(self.vault, asked, model, self.state, now=self.now, home_dir=self.home), model.asked[0]

    def test_a_draft_holds_only_what_fits(self):
        t(self.vault, "church", scheduled="2026-11-28T14:00", estimate=90)
        t(self.vault, "speak", projects=("French",), estimate=5, modified="2026-11-22T10:00:00Z")
        t(self.vault, "photos")
        three = (suggestion("L1", "17:00", 5), suggestion("", "18:00", 20, title="Read: one / page", project="French"), suggestion("L2", "16:00"))
        shown = [("photos", "16:00", 30, None, "task"), ("speak", "17:00", 5, "French", "task"), ("Read one page", "18:00", 20, "French", "new")]
        good, prompt = self.draft(*three)
        self.assertEqual([(s["title"], s["at"], s["dur"], s["project"], s["id"].split(":")[0]) for s in good["suggestions"]], shown[1:])
        with mock.patch.object(day, "THINGS", 4):  # the user's own number
            self.assertEqual(len(self.draft(*three)[0]["suggestions"]), 3)
        self.assertEqual((good["say"], good["day"]), ("Two things.", "2026-11-28"))
        for needed in ("Saturday 28 November 2026 (today)", "12:15 now", "12:15 to 22:45", "- T1 | 14:00 | church | 90 min",
                       "L1 | speak | project: French | 5 min", "## French", "Room for suggestions: 2."):
            self.assertIn(needed, prompt)
        bad = [suggestion("L1", "09:00"), suggestion("L1", "14:30"), suggestion("L1", "13:45"), suggestion("L9"), suggestion("L1", "25:00"),
               suggestion("L1", minutes=0), suggestion("L1", minutes=500), suggestion("", title="photos"), suggestion("", title="Church"),
               suggestion(), "text", {"ref": "L1"}, suggestion("L1", "23:15")]
        for item in bad:
            result, _ = self.draft(item)
            self.assertEqual((result["suggestions"], result["say"]), ([], "Nothing I thought of fits this day. That’s fine."), item)
        result, _ = self.draft(suggestion("L1", "17:00"), suggestion("L1", "18:00"), suggestion("L2", "17:15"))
        self.assertEqual(([s["at"] for s in result["suggestions"]], result["say"]), (["17:00"], "This is what fits."))

    def test_what_he_says_is_done_gets_a_button_and_nothing_is_written(self):
        t(self.vault, "church", scheduled="2026-11-28T14:00", estimate=90)
        t(self.vault, "speak", projects=("French",)), t(self.vault, "daily", scheduled="2026-11-28", extra="recurrence: 'FREQ=DAILY'\n")
        before = digest(self.vault)
        result, _ = self.draft(suggestion("L1", "18:00"), say="Press DONE beside L1 and T9.", finished=[*day._own(self.plan()), "L1", "L1", "L99", 3, None],
                               words="church and speaking are done")
        self.assertEqual((sorted(result["finished"]), result["suggestions"], result["say"]),
                         (["task:Tasks/church.md", "task:Tasks/speak.md"], [], "Press DONE beside “speak” and T9."))
        self.assertEqual(digest(self.vault), before)

    def test_a_sentence_changes_the_suggestions_he_has(self):
        t(self.vault, "church", scheduled="2026-11-28T14:00")
        t(self.vault, "speak", modified="2026-11-22T10:00:00Z")
        t(self.vault, "photos")
        first, _ = self.draft(suggestion("L1", "17:00"), suggestion("", "18:00", title="Read a page"))
        gone = {"id": "task:Tasks/gone.md", "title": "gone", "at": "19:00", "dur": 5}
        second, prompt = self.draft(suggestion("S2", "20:00"), suggestion("S1", "19:00"), say="Later then.", words="only the evening",
                                    drafted=[*first["suggestions"], gone], left_out=[{"id": "task:Tasks/photos.md", "title": "photos"}])
        self.assertEqual([(s["id"], s["at"]) for s in second["suggestions"]], [(s["id"], a) for s, a in zip(first["suggestions"], ("19:00", "20:00"))])
        self.assertIn("They tell you\nonly the evening", prompt)
        self.assertIn("left these out just now\n- photos", prompt)
        self.assertIn("## Loose ends\n(none)", prompt)
        self.assertNotIn("gone", prompt)

    def test_no_model_no_suggestions_and_a_daily_limit(self):
        before = digest(self.vault)
        for code, told in (("model_network_error", "No connection"), ("model_usage_limit", "limit"), ("model_unavailable", "Choose another"), ("model_failed", "ask again")):
            with self.assertRaisesRegex(Told, told):
                day.draft(self.vault, {}, Model(Refused(code)), self.state, now=self.now, home_dir=self.home)
        with self.assertRaisesRegex(Told, "ask again"):
            day.draft(self.vault, {}, Model({"say": 1}), self.state, now=self.now, home_dir=self.home)
        with mock.patch.object(daybook, "DAILY_CALLS", 5), self.assertRaisesRegex(Told, "limit"):
            day.draft(self.vault, {}, Model({}), self.state, now=self.now, home_dir=self.home)
        self.assertEqual(digest(self.vault), before)

    def test_stuck_sends_only_the_name_and_the_words(self):
        t(self.vault, "speak", projects=("French",))
        resume.begin(self.home, "task:Tasks/speak.md", self.now)
        resume.change_line(self.home, "task:Tasks/speak.md", "PRIVATE LINE", self.now)
        model = Model({"step": " Say one\nsentence. "})
        asked = {"title": "speak", "words": "It’s too big\n## Steps", "before": ["Open the book.", 3], "line": "PRIVATE LINE", "apps": ["Anki"]}
        self.assertEqual(day.smaller(asked, model, self.state), {"ok": True, "step": "Say one sentence."})
        self.assertEqual(model.asked, ["The task: speak\nThey say: It’s too big ## Steps\n\n## Steps already offered\n- Open the book.\n- "])
        for code, told in (("model_network_error", "No connection"), ("model_usage_limit", "limit"), ("model_unavailable", "Choose another"), ("model_failed", "ask again")):
            with self.assertRaisesRegex(Told, told):
                day.smaller(asked, Model(Refused(code)), self.state)
        for bad in ({}, {"step": " "}, {"step": 4}, {"step": "x" * 161}, []):
            with self.assertRaisesRegex(Told, "ask again"):
                day.smaller(asked, Model(bad), self.state)
        with mock.patch.object(daybook, "DAILY_CALLS", 10), self.assertRaisesRegex(Told, "10 questions today"):
            day.smaller(asked, Model({"step": "x"}), self.state)

    # Something to say (change 0027)

    SET = {"fits": True, "question": "Racontez un moment drôle au travail.", "begin": "L’autre jour…", "example": "L’autre jour, j’ai ri.",
           "words": [{"hint": h, "say": s} for h, s in (("the other day", "l’autre jour"), ("to laugh", "rire"), ("suddenly", "tout à coup"))]}

    SPEAK = "task:Tasks/speak.md"

    def prepare(self, name="speak", reply=None, meanwhile=None, **more):
        """`meanwhile` happens while the model is thinking."""
        model = Model(self.SET if reply is None else reply)
        if meanwhile:
            propose = model.propose
            model.propose = lambda prompt: (meanwhile(), propose(prompt))[1]
        return day.prepare_task(self.vault, f"task:Tasks/{name}.md", model, self.state, now=self.now, home_dir=self.home, **more), model.asked

    def shown(self, name="speak"):
        """What the panel gets for a task after a fresh read: its set, or None."""
        found = home.read_home(self.vault, self.now, kit_dir=self.tmp / "kits", state_dir=self.home).tasks.get(f"task:Tasks/{name}.md")
        seen = prepare.view(prepare.load(self.home), found, full=True)
        return seen and seen["set"]

    def used(self, missing="", name="speak"):
        return prepare.said(self.home, f"task:Tasks/{name}.md", self.shown(name)["key"], missing)

    def test_nothing_is_prepared_without_a_yes_and_little_is_sent(self):
        t(self.vault, "speak", projects=("French",), estimate=5)
        t(self.vault, "PRIVATE other task", projects=("Finish the thesis",))
        t(self.vault, "letter", projects=("Job search",))
        (self.vault / "Perseverance/Goals.md").write_text("# Goals\n## French\nAround B1.\n- [ ] Tell a story\n## Thesis\nPRIVATE thesis\n# Around\n## French\nPRIVATE background\n")
        resume.begin(self.home, "task:Tasks/speak.md", self.now)
        resume.stop(self.home, "PRIVATE line", self.now)
        before = digest(self.vault)
        for name, more in (("speak", {}), ("letter", {"once": True}), ("gone", {"once": True})):
            with self.assertRaisesRegex(Told, "changed"):
                self.prepare(name, **more)
        result, [prompt] = self.prepare(once=True)  # he asked to see one before deciding
        self.assertEqual(result, {"ok": True, "fits": True})
        for needed in ("The language: French", "The task: speak", "Around B1.", "Tell a story"):
            self.assertIn(needed, prompt)
        self.assertNotIn("PRIVATE", prompt)
        self.assertEqual(digest(self.vault), before)
        self.assertEqual((self.home / "prepared.json").stat().st_mode & 0o777, 0o600)

    def test_a_set_waits_until_it_was_used_and_missing_words_come_back_once(self):
        t(self.vault, "speak", projects=("French",))
        self.assertTrue(prepare.allow(self.home, "French", True) and not prepare.allow(self.home, "Klingon", True))
        id = "task:Tasks/speak.md"
        self.prepare()
        self.assertEqual(self.prepare()[1], [])  # it is ready already: nothing is asked
        self.assertIn("Racontez un moment drôle", self.prepare(another=True)[1][0])  # and not repeated
        key = self.shown()["key"]
        self.assertEqual([prepare.put_away(self.home, id, key), prepare.put_away(self.home, id, key)], [1, 2])
        self.assertTrue(self.used(" to refuse politely ,\n to insist"))
        self.assertEqual((prepare.said(self.home, id, key, ""), prepare.put_away(self.home, id, key)), (False, None))
        self.assertIn("## Words they were missing\n- to refuse politely\n- to insist", self.prepare()[1][0])
        self.assertEqual(prepare.put_away(self.home, id, self.shown()["key"]), 1)
        self.used("to insist")  # still missing; and the other one never came
        self.assertEqual(prepare.load(self.home)["missing"], {"French": ["to refuse politely", "to insist"]})
        self.prepare()
        prepare.allow(self.home, "French", False)
        self.assertEqual(prepare.load(self.home)["ready"], {})
        with self.assertRaises(Told):
            self.prepare()

    def test_a_late_answer_does_not_come_back_after_a_no(self):
        t(self.vault, "speak", projects=("French",))
        def no(): prepare.allow(self.home, "French", False)
        prepare.allow(self.home, "French", True)
        late = {"ok": True, "fits": False, "late": True}
        self.assertEqual(self.prepare(meanwhile=no)[0], late)
        self.assertEqual((self.shown(), prepare.load(self.home)["allowed"]), (None, {"French": False}))
        self.assertEqual(self.prepare(once=True)[0], {"ok": True, "fits": True})  # asked to see one: no standing yes comes of it
        self.assertEqual(prepare.load(self.home)["allowed"], {"French": False})
        self.assertEqual(self.prepare(once=True, another=True, meanwhile=no)[0], late)
        self.assertIsNone(self.shown())

    def test_only_the_newest_request_is_answered(self):
        t(self.vault, "speak", projects=("French",))
        prepare.allow(self.home, "French", True)
        def no_then_yes_and_a_new_one():
            prepare.allow(self.home, "French", False)
            prepare.allow(self.home, "French", True)
            self.prepare(reply={**self.SET, "question": "B"})
        self.assertTrue(self.prepare(reply={**self.SET, "question": "A"}, meanwhile=no_then_yes_and_a_new_one)[0]["late"])
        self.assertEqual(self.shown()["question"], "B")

    def test_a_set_belongs_to_the_task_it_was_made_for(self):
        t(self.vault, "speak", projects=("French",))
        t(self.vault, "other", projects=("French",))
        for name in ("French", "Chinese"):
            prepare.allow(self.home, name, True)
        self.prepare()
        self.prepare("other")
        note = self.vault / "Tasks/speak.md"
        whole = note.read_text()
        note.write_text(whole.replace("status: open", "status: open\nplanned: '2026-11-29'"))
        self.assertIsNotNone(self.shown())  # another day: the same task
        for before, after in (("French", "Chinese"), ("title: speak", "title: Tell a story"), ("status: open", "status: done"),
                              ("dateCreated: '2026-11-01", "dateCreated: '2026-11-02")):
            self.assertIn(before, whole)
            note.write_text(whole.replace(before, after))
            self.assertIsNone(self.shown(), after)
        note.unlink()
        self.assertIsNone(self.shown())
        self.assertIsNotNone(self.shown("other"))
        for change in (note.unlink, lambda: note.write_text(whole.replace("title: speak", "title: Buy stamps"))):
            note.write_text(whole)  # it goes, or becomes another task, while the model is thinking
            self.assertTrue(self.prepare(another=True, meanwhile=change)[0]["late"])
        note.write_text(whole.replace("title: speak", "title: Sort cards"))
        self.prepare(reply={**self.SET, "fits": False})
        note.write_text(whole.replace("title: speak", "title: Tell a story"))
        self.assertEqual(self.prepare()[0], {"ok": True, "fits": True})  # the old "nothing to say" was about another task

    def test_a_missing_word_stays_until_an_exercise_had_it(self):
        t(self.vault, "speak", projects=("French",))
        prepare.allow(self.home, "French", True)
        self.prepare()
        self.used("to postpone, To  laugh, soudain, to postpone")
        self.assertEqual(prepare.load(self.home)["missing"], {"French": ["to postpone", "To laugh", "soudain"]})
        self.prepare()
        self.used("")  # it had “to laugh”; “soudain” is not “suddenly”, and nobody supplied “to postpone”
        self.assertEqual(prepare.load(self.home)["missing"], {"French": ["to postpone", "soudain"]})
        self.prepare(reply={**self.SET, "words": [*self.SET["words"], {"hint": "to postpone", "say": "reporter"}]})
        self.used("To postpone")  # it was there, and is still missing
        self.assertEqual(prepare.load(self.home)["missing"], {"French": ["soudain", "To postpone"]})
        with self.assertRaises(Told):
            self.prepare(reply=Refused("model_network_error"))
        self.assertEqual(prepare.load(self.home)["missing"], {"French": ["soudain", "To postpone"]})

    def test_a_word_from_the_lab_is_asked_for_on_its_day(self):
        t(self.vault, "speak", projects=("French",))
        prepare.allow(self.home, "French", True)
        today = self.now.date()
        prepare.bring_back(self.home, "French", {"un préavis": [today.isoformat(), (today + timedelta(days=2)).isoformat()], "relancer": [(today + timedelta(days=1)).isoformat()]})
        asked = self.prepare(reply={**self.SET, "words": [*self.SET["words"], {"hint": "to give notice", "say": "donner un préavis"}]})[1][0]
        self.assertIn("- un préavis", asked)
        self.assertNotIn("relancer", asked)
        self.used("")
        self.assertNotIn("préavis", self.prepare()[1][0])

    def test_a_late_press_leaves_the_next_set_alone(self):
        t(self.vault, "speak", projects=("French",))
        self.prepare(once=True)
        old = self.shown()["key"]
        self.prepare(once=True, another=True)
        self.assertEqual((prepare.said(self.home, self.SPEAK, old, "a word"), prepare.put_away(self.home, self.SPEAK, old)), (False, None))
        self.assertIsNotNone(self.shown())
        self.assertEqual((prepare.load(self.home)["missing"], prepare.load(self.home)["refused"]), ({}, {}))
        self.assertTrue(self.used())
        self.assertFalse(prepare.said(self.home, self.SPEAK, old, ""))

    def test_other_tasks_and_a_damaged_file_do_no_harm(self):
        for name in ("speak", "other"):
            t(self.vault, name, projects=("French",))
        prepare.allow(self.home, "French", True)
        self.prepare(meanwhile=lambda: self.prepare("other"))  # both write; neither loses the other
        self.assertTrue(self.shown() and self.shown("other"))
        whole = json.loads((self.home / "prepared.json").read_text())
        damaged = {**whole, "missing": {"French": "x", "German": ["Zug", 4]}, "refused": 7, "asked": {"French": None},
                   "sets": {self.SPEAK: {**self.SET, "language": "French", "brought": []}},  # as written before this change
                   "ready": {**whole["ready"], self.SPEAK: {"fits": True, "language": "French"}, "x": 3}}
        (self.home / "prepared.json").write_text(json.dumps(damaged))
        state = prepare.load(self.home)
        self.assertEqual((state["allowed"], state["missing"], list(state["ready"])), ({"French": True}, {"German": ["Zug"]}, ["task:Tasks/other.md"]))
        self.assertIsNone(self.shown())
        self.assertEqual(self.prepare()[0], {"ok": True, "fits": True})

    def test_an_exercise_that_does_not_fit_or_is_damaged_is_not_shown(self):
        t(self.vault, "speak", projects=("French speaking",))
        prepare.allow(self.home, "French", True)
        self.assertEqual(self.prepare(reply={**self.SET, "fits": False})[0], {"ok": True, "fits": False})
        self.assertEqual(self.prepare()[1], [])  # not asked again and again
        self.assertIsNone(self.shown())
        saved = (self.home / "prepared.json").read_bytes()
        for bad in ({}, [], {**self.SET, "words": []}, {**self.SET, "words": [{"hint": "x"}] * 5}, {**self.SET, "question": ""},
                    {**self.SET, "example": "x" * 701}, {**self.SET, "begin": 4}):
            with self.assertRaisesRegex(Told, "Nothing came back"):
                self.prepare(reply=bad, another=True)
        with self.assertRaisesRegex(Told, "START works as always"):
            self.prepare(reply=Refused("model_network_error"), another=True)
        self.assertEqual((self.home / "prepared.json").read_bytes(), saved)
        (self.home / "prepared.json").write_text('{"sets": 4, "allowed"')
        self.assertEqual(prepare.load(self.home)["allowed"], {})

    # Task notes

    def test_done_uses_the_status_tasknotes_counts_as_completed(self):
        settings = self.vault / ".obsidian/plugins/tasknotes/data.json"
        value = json.loads(settings.read_text())
        status = lambda value, order, **more: {"value": value, "order": order, "isCompleted": True, **more}
        for statuses, expected in (([status("later", 3), status("dropped", 1, isSkipped=True), status("finished", 2), {"value": "open", "order": 0}], "finished"),
                                   ([], None), ([status('a"b', 1)], None)):
            settings.write_text(json.dumps({**value, "customStatuses": statuses}))
            if expected:
                self.assertEqual(tasks.done_status(self.vault), expected)
            else:
                with self.assertRaisesRegex(Told, "completed"):
                    tasks.done_status(self.vault)
        # A status kept under another name than the settings say is not guessed at.
        settings.write_text(json.dumps({**value, "fieldMapping": {**FIELDS, "status": "state"}}))
        path = t(self.vault, "church")
        before = path.read_bytes()
        with self.assertRaisesRegex(Told, "Change it in Obsidian"):
            changes.change(self.vault, {"path": "Tasks/church.md", "title": "church"}, "done", self.home, self.now)
        self.assertEqual(path.read_bytes(), before)

    def test_edits_keep_every_other_byte_or_refuse(self):
        edit = lambda text, value='"2026-12-27T10:30"': tasks.edit_note(text, {"scheduled": value})
        for old, new in (('scheduled: 2026-12-01\n', 'scheduled: "2026-12-27T10:30"\n'), ("scheduled: '2026-12-01'\r\n", "scheduled: '2026-12-27T10:30'\r\n"),
                         ("scheduled:\n", 'scheduled: "2026-12-27T10:30"\n')):
            nl = "\r\n" if "\r" in old else "\n"
            head, tail = f"---{nl}title: Ж{nl}", f"tags:{nl}  - task{nl}---{nl}scheduled: body\n\u2028end"
            self.assertEqual(edit(head + old + tail), head + new + tail)
        self.assertEqual(edit("---\ntitle: x\ntags:\n- task\n---"), '---\ntitle: x\ntags:\n- task\nscheduled: "2026-12-27T10:30"\n---')
        self.assertEqual(edit("---\nscheduled: 2026-12-01\n---\n", None), "---\n---\n")
        self.assertEqual(edit("---\nother.scheduled: 1\n---\n", None), "---\nother.scheduled: 1\n---\n")
        for odd in ("no frontmatter", "---\nscheduled: x\n", "---\nscheduled: a\nscheduled: b\n---\n", "---\nscheduled: >\n  2026\n---\n",
                    "---\nscheduled: 2026-12-01 # mine\n---\n", "---\nscheduled:\n  - a\n---\n", "---\nscheduled:\n- a\n---\n",
                    "---\nscheduled: [a]\n---\n", '---\nscheduled: "a\\"b"\n---\n', "---\nscheduled: &x 1\n---\n"):
            with self.assertRaises(ValueError, msg=odd):
                edit(odd)

    def test_commands(self):
        t(self.vault, "church", scheduled=datetime.now(UTC).date().isoformat())

        def run(*args, text=""):
            out = io.StringIO()
            with mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.tmp / "xdg")), mock.patch("sys.stdin", io.StringIO(text)), \
                    contextlib.redirect_stdout(out):
                code = day.main(["--vault", str(self.vault), "--timezone", "UTC", *args])
            result = json.loads(out.getvalue())
            self.assertEqual(code == 0, result["ok"])
            return result
        for args, saved in ((("Finish the thesis", "Thesis", "French"), ["Thesis", "French"]), (("Finish the thesis",), []),
                            (("--not-a-goal", "--", "Finish the thesis"), None), (("--", "- odd", "Thesis"), ["Thesis"])):
            self.assertEqual(run("link", *args), {"ok": True})
            goal = "- odd" if "- odd" in args else "Finish the thesis"
            self.assertEqual(goals.load_links(self.tmp / "xdg/perseverance-ai/home")[goal], saved)
        for broken in ("", "[]", '{"changes": 1}'):
            self.assertFalse(run("accept", text=broken)["ok"])
        self.assertFalse(run("take-back", text='{"talk": "x", "id": "y"}')["ok"])
        day.State(self.tmp / "xdg/perseverance-ai/day").count_call(day.QUESTION)
        folder = self.tmp / "xdg/perseverance-ai/day"
        self.assertEqual({oct(p.stat().st_mode & 0o777) for p in folder.iterdir()} | {oct(folder.stat().st_mode & 0o777)}, {"0o600", "0o700"})


if __name__ == "__main__":
    with reuse_reads():
        unittest.main()

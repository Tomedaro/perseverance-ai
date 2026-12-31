#!/usr/bin/env python3
"""The conversation about goals (ADR 0020): the real reader, scratch vaults and a scripted model."""
from __future__ import annotations

import unittest
from datetime import timedelta

from ai_system import change as changes
from ai_system import goals, home, lab, prepare, resume, talk, tasks
from ai_system.files import Refused, Told
from ai_system.reminders import planned_days
from day_smoke import Model, Scratch
from home_smoke import t
from same_vault import reuse_reads
from tasknotes_reader_smoke import digest

NOTE = """# Goals

## French
Good enough to get hired. First priority.

- [x] Pass B2
- [ ] A first interview

## Choose a field
The current job is temporary.

# Around the goals

## Constraints
- Wake up at 7:30.
"""


def change(kind, **more):
    return {"kind": kind, "goal": "", "line": "", "text": "", "task": "", "project": "", "day": "", "time": "",
            "there_when": "", "step": "", "points": [], "milestones": [], "tasks": [], "minutes": 0, "why": "They said so.", **more}


def done_today(test):
    found = home.read_home(test.vault, test.now, kit_dir=test.tmp / "kits", state_dir=test.home).view["today"]
    return [r["title"] for r in found if r["status"] == "done"]


class Talk(Scratch):
    def setUp(self):
        super().setUp()
        self.note = self.vault / goals.GOALS_NOTE
        self.note.write_text(NOTE)
        t(self.vault, "letter", projects=("French",), estimate=30)
        t(self.vault, "speak", scheduled="2026-11-30T19:30", projects=("French",))
        t(self.vault, "photos", scheduled="2026-11-26")
        t(self.vault, "drill", scheduled="2026-11-20", extra="recurrence: 'FREQ=DAILY'\n")

    def answer(self, *changes, said="French only twice a week", drop=(), **more):
        model = Model({"say": "Twice, then.", "changes": list(changes), "drop": list(drop)})
        asked = {"talk": "1", "who": "chatgpt", "said": [{"me": True, "text": said}], **more}
        found = talk.answer(self.vault, asked, model, self.state, now=self.now, home_dir=self.home)
        self.prompt = model.asked[0]
        self.label = {line.split(" | ")[1]: line.split(" | ")[0][2:] for line in self.prompt.splitlines() if line.startswith("- T")}
        return found

    def accept(self, *changes, talk_id="1"):
        return talk.accept(self.vault, {"talk": talk_id, "changes": list(changes)}, self.state, now=self.now, home_dir=self.home)

    def back(self, one):
        return talk.take_back(self.vault, {"talk": "1", "id": one["id"]}, self.state, now=self.now, home_dir=self.home)

    def shown(self, *changes, **more):
        return [(c["head"], c["old"], c["new"], c["more"]) for c in self.answer(*changes, **more)["changes"]]

    # Asking

    def test_what_is_sent_and_nothing_is_written(self):
        before = digest(self.vault)
        found = self.answer(waiting=[{"id": "x", "kind": "milestone", "head": "French", "new": "+ Call"}], refused=[{"kind": "whole goal", "head": "Chess", "parts": [{"name": "WHY", "lines": ["Fun."]}]}], drop=["P1", "P9"])
        self.assertEqual((found["say"], found["drop"], digest(self.vault)), ("Twice, then.", ["x"], before))
        for needed in ("Wake up at 7:30.", "| letter | no day | project: French | 30 min", "| speak | 2026-11-30 19:30 |", "repeats", "P1 | milestone",
                       "do not propose it again\n- P1 | whole goal | Chess | why: Fun.", "THEY: French only twice a week", "- French | tasks under it: T3, T4 | nothing finished yet", "- Choose a field | tasks under it: none |"):
            self.assertIn(needed, self.prompt)
        t(self.vault, "letter", extra="tags: [task, archived]\n")
        self.answer()
        self.assertNotIn("letter", self.prompt)

    def test_the_question_before_a_decision_is_there_only_after_his_yes(self):
        asked, today = "what would show them that they are wrong", self.now.date()
        lab.finish(self.home, "rule", {"expected": True, "tries": [{"numbers": ["1", "2", "3"], "expected": True}], "rule": "up", "says": [True] * 5}, today)
        self.answer()
        self.assertNotIn(asked, self.prompt)
        lab.switch(self.home, "rule", True, today)
        self.answer()
        self.assertIn(asked, self.prompt)
        lab.forget(self.home, "rule")
        self.answer()
        self.assertNotIn(asked, self.prompt)

    def test_changes_are_shown_as_before_and_after(self):
        self.answer()
        at = self.label
        self.assertEqual(self.shown(
            change("add to goal", goal="French", text="Twice a week."), change("change line", line="The current job is temporary.", text=""),
            change("move task", task=at["letter"], day="2026-12-01", time="19:30", minutes=15), change("move task", task=at["speak"]),
            change("let go task", task=at["photos"]), change("new task", text="Call: the school?", project="French", day="2026-11-29", minutes=10)),
            [("French · your goals note", "", "+ Twice a week.", ""), ("A line · your goals note", "The current job is temporary.", "removed", ""),
             ("letter", "no day", "TUE 01 DEC · 19:30 · 15 min", ""), ("speak", "MON 30 NOV · 19:30", "no day", ""),
             ("photos", "THU 26 NOV", "let go", "The note stays, archived."), ("New task", "", "+ Call the school", "SUN 29 NOV · 10 min · French")])

    def test_a_long_title_ends_with_a_whole_word(self):
        one = self.answer(change("new task", text="Write down " + "everything " * 12))["changes"][0]
        self.assertTrue(one["title"].endswith(" everything") and len(one["title"]) <= 80, one["title"])

    def test_what_does_not_fit_is_left_out_and_said(self):
        self.answer()
        at = self.label
        bad = [change("add to goal", goal="Chess", text="x"), change("add to goal", goal="Constraints", text="x"), change("add to goal", goal="French", text="## "),
               change("add to goal", goal="French", text="buy it #task"), change("whole goal", goal="french", text="x"), change("whole goal", goal="Chess"), change("whole goal", goal="French", text="Good enough to get hired. First priority."),
               change("milestone reached", goal="French", line="Pass B2"), change("milestone reached", goal="French", line="Something else"), change("understood"), change("change line", line="Something else", text="x"),
               change("change line", line="French", text="x"), change("move task", task=at["drill"], day="2026-12-01"), change("move task", task="T99", day="2026-12-01"),
               change("move task", task=at["letter"], day="2026-11-27"), change("move task", task=at["letter"], day="2026-11-28", time="09:00"),
               change("move task", task=at["letter"]), change("move task", task=at["letter"], day="2026-02-30"), change("new task", text="LETTER"),
               change("rename task", task=at["letter"], text="photos"), change("rename goal", goal="French", text="Choose a field"), {"kind": "erase all"}, "text"]
        for one in bad:
            found = self.answer(one)
            self.assertEqual((found["changes"], "didn’t fit" in found["left_out"]), ([], True), one)
        for reply in ({}, {"say": "", "changes": [], "drop": []}, []):
            with self.assertRaisesRegex(Told, "send it again"):
                talk.answer(self.vault, {"talk": "1", "who": "chatgpt", "said": [{"me": True, "text": "x"}]}, Model(reply), self.state, now=self.now, home_dir=self.home)
        with self.assertRaisesRegex(Told, "limit"):
            talk.answer(self.vault, {"talk": "1", "who": "chatgpt", "said": [{"me": True, "text": "x"}]}, Model(Refused("model_usage_limit")), self.state, now=self.now, home_dir=self.home)

    # The goals note

    def test_a_refusal_names_who_was_asked(self):
        for who, code, told in (("claude", "model_usage_limit", "Claude’s usage limit is reached. Resets 3am. "), ("chatgpt", "model_network_error", "No connection to ChatGPT. "),
                                ("claude", "model_not_logged_in", "Claude is logged out. Run “nix run ~/perseverance-ai” in a terminal. ")):
            asked = {"talk": "1", "who": who, "said": [{"me": True, "text": "x"}]}
            with self.assertRaises(Told) as refused:
                talk.answer(self.vault, asked, Model(Refused(code, "resets 3am")), self.state, now=self.now, home_dir=self.home)
            self.assertEqual(str(refused.exception), told + talk.QUESTION.instead)

    def test_each_change_of_the_note(self):
        for one, old, new in (
                (change("add to goal", goal="Choose a field", text="- Small steps."), "is temporary.\n", "is temporary.\n\nSmall steps.\n"),
                (change("add to goal", goal="French", text="Twice a week."), "priority.\n", "priority.\n\nTwice a week.\n"),
                (change("milestone", goal="French", text="[ ] A call"), "interview\n", "interview\n- [ ] A call\n"),
                (change("milestone", goal="Choose a field", text="Three talks"), "is temporary.\n", "is temporary.\n\n- [ ] Three talks\n"),
                (change("change line", line="A first interview", text="An interview in March"), "A first interview", "An interview in March"),
                (change("change line", line="- Wake up at 7:30.", text="Wake up at 7."), "at 7:30.", "at 7."),
                (change("milestone reached", goal="French", line="A first interview"), "[ ] A first", "[x] A first"),
                (change("whole goal", goal="Clean up", text="Close old things."), "temporary.\n", "temporary.\n\n## Clean up\nClose old things.\n"),
                (change("whole goal", goal="Chess", text="I like it.", there_when="I win one game.", milestones=["Learn an opening", "- [ ] Join a club"]), "temporary.\n",
                 "temporary.\n\n## Chess\nI like it.\n\nThere when: I win one game.\n\n- [ ] Learn an opening\n- [ ] Join a club\n"),
                (change("whole goal", goal="French", there_when="I work in French.", milestones=["Pass B2", "A second one"]),
                 "priority.\n\n- [x] Pass B2\n- [ ] A first interview\n", "priority.\n\nThere when: I work in French.\n\n- [x] Pass B2\n- [ ] A first interview\n- [ ] A second one\n"),
                (change("understood", points=["I want to choose my work.", "Evenings are short."]), "at 7:30.\n",
                 "at 7:30.\n\n## Where I am going\n- I want to choose my work.\n- Evenings are short.\n"),
                (change("rename goal", goal="French", text="Speak French"), "## French", "## Speak French"),
                (change("remember", text="Thursdays are impossible."), "at 7:30.\n", "at 7:30.\n\n## To remember\n- Thursdays are impossible.\n")):
            self.assertEqual(talk.apply_to_note(NOTE, one), NOTE.replace(old, new), one)
            crlf = NOTE.replace("\n", "\r\n")
            self.assertEqual(talk.apply_to_note(crlf, one), crlf.replace(old.replace("\n", "\r\n"), new.replace("\n", "\r\n")), one)
        first = talk.apply_to_note(NOTE, change("understood", points=["Old."]))
        self.assertEqual(talk.apply_to_note(first, change("understood", points=["New.", "More."])), first.replace("- Old.", "- New.\n- More."))
        self.assertEqual(goals.background_lines(first, "Where I am going"), ["Old."])
        self.assertIn("priority.\nFor me.\n\n- [x]", talk.apply_to_note(NOTE, change("whole goal", goal="French", text="For me.")))
        there = talk.apply_to_note(NOTE, change("whole goal", goal="French", there_when="One."))
        self.assertEqual(talk.apply_to_note(there, change("whole goal", goal="French", there_when="Two.")), there.replace("One.", "Two."))
        aside = talk.apply_to_note(NOTE, change("put goal aside", goal="French"))
        self.assertEqual([g.name for g in goals.parse_goals(aside)], ["Choose a field"])
        self.assertEqual(sorted(aside.split()), sorted(NOTE.split()))  # every word is still there

    def test_a_note_without_background_or_without_anything(self):
        for text in (None, "", "# Goals\n\n## French\nSpeak.\n", "## French\nSpeak.\n", "---\ntags: [x]\n---\n## French\nSpeak.\n"):
            for one in (change("remember", text="No Thursdays."), change("whole goal", goal="Chess", text="Play.")):
                before = [g.name for g in goals.parse_goals(text or "")]
                after = talk.apply_to_note(text, one)
                self.assertEqual([g.name for g in goals.parse_goals(after)], before + ["Chess"] * (one["kind"] == "whole goal"), after)
        aside = talk.apply_to_note("# Goals\n## French\nSpeak.\n## Chess\n", change("put goal aside", goal="French"))
        self.assertEqual(aside, "# Goals\n## Chess\n\n# Around the goals\n\n## French\nSpeak.\n")
        with self.assertRaises(ValueError):  # not ours to straighten
            talk.apply_to_note("# Goals\r\n## French\nSpeak.\n", change("remember", text="x"))

    # Accepting and taking back

    def test_every_accepted_change_can_be_taken_back_in_any_order(self):
        self.answer()
        at, before = self.label, digest(self.vault)
        found = self.answer(change("add to goal", goal="French", text="Twice a week."), change("remember", text="No Thursdays."),
                            change("move task", task=at["letter"], day="2026-12-01", time="19:30", minutes=15), change("let go task", task=at["photos"]),
                            change("new task", text="Ask Marie", project="French", day="2026-11-29"))["changes"]
        for order in (found, found[::-1], found[2:] + found[:2]):
            self.assertEqual(self.accept(*found), {"ok": True, "done": [c["id"] for c in found], "failed": [], "prepare": []})
            letter = self.text("letter")
            self.assertIn('planned: "2026-12-01T19:30"', letter.replace("'", '"'))
            self.assertIn("estimate: 15", letter)
            self.assertIn("  - archived\n", self.text("photos"))
            self.assertIn("Twice a week.", self.note.read_text())
            self.assertTrue((self.vault / tasks.tasks_folder(self.vault) / "Ask Marie.md").is_file())
            loose = home.read_home(self.vault, self.now, kit_dir=self.tmp, state_dir=self.home).view["loose"]
            self.assertNotIn("photos", [r["title"] for r in loose])
            for one in order:
                self.assertEqual(self.back(one), {"ok": True})
            self.assertEqual(digest(self.vault), before)
        with self.assertRaisesRegex(Told, "any more"):
            self.back(found[0])

    def test_changes_that_build_on_each_other(self):
        first = self.answer(change("whole goal", goal="Chess", text="Play."))["changes"]
        self.accept(*first)
        second = self.answer(change("add to goal", goal="Chess", text="On Sundays."))["changes"]
        self.accept(*second)
        with self.assertRaisesRegex(Told, "builds on this one"):
            self.back(first[0])
        self.back(second[0])
        self.back(first[0])
        self.assertEqual(self.note.read_text(), NOTE)

    def test_a_note_changed_meanwhile_is_left_alone(self):
        self.answer()
        found = self.answer(change("move task", task=self.label["letter"], day="2026-12-01"), change("remember", text="No Thursdays."))["changes"]
        t(self.vault, "letter", projects=("French",), estimate=45)
        self.note.write_text(NOTE + "\nMine.\n")
        before = digest(self.vault)
        result = self.accept(*found)
        self.assertEqual((result["done"], len(result["failed"]), digest(self.vault)), ([], 2, before))
        fresh = self.answer(change("remember", text="No Thursdays."))["changes"]
        self.accept(*fresh)
        self.note.write_text(self.note.read_text() + "More.\n")
        with self.assertRaisesRegex(Told, "changed since"):
            self.back(fresh[0])
        with self.assertRaisesRegex(Told, "any more"):  # another conversation
            talk.take_back(self.vault, {"talk": "2", "id": fresh[0]["id"]}, self.state, now=self.now, home_dir=self.home)

    def test_what_he_says_is_done_is_marked_done_and_lights_its_goal(self):
        self.answer()
        letter, photos, before = self.label["letter"], self.label["photos"], digest(self.vault)
        found = self.answer(change("task done", task=letter), change("task done", task=photos, day="2026-11-26"))["changes"]
        self.assertEqual([(c["head"], c["old"], c["new"]) for c in found], [("letter", "loose end", "✓ done"), ("photos", "THU 26 NOV", "✓ done · THU 26 NOV")])
        self.assertEqual(self.accept(*found)["failed"], [])
        self.assertIn('status: "done"', self.text("letter").replace("'", '"'))
        self.assertIn("2026-11-28", self.text("letter"))
        view = home.read_home(self.vault, self.now, kit_dir=self.tmp, state_dir=self.home).view
        self.assertEqual({r["title"] for r in view["loose"]} & {"letter", "photos"}, set())
        self.assertEqual(view["goals"]["rows"][0]["days"], 0)
        self.assertEqual(done_today(self), ["letter"])
        for one in found:
            self.back(one)
        self.assertEqual(digest(self.vault), before)
        for bad in (change("task done", task=letter, day="2026-11-29"), change("task done", task=letter, day="soon"), change("task done", task=self.label["drill"])):
            self.assertEqual(self.answer(bad)["changes"], [], bad)

    # What follows a change

    LETTER = "task:Tasks/letter.md"

    def place(self, id=LETTER):
        """Whether the task is started, and its line."""
        state = resume.load(self.home, self.now)
        return bool(state["on"] and state["on"]["id"] == id), state["places"].get(id, {}).get("line")

    def test_a_change_has_the_same_consequences_as_in_tasks(self):
        prepare.allow(self.home, "French", True)
        self.answer()
        letter, before = self.label["letter"], self.text("letter")
        tomorrow = (True, "half a page")
        for what, card in {"done": change("task done", task=letter), "let-go": change("let go task", task=letter),
                           "day:2026-11-29": change("move task", task=letter, day="2026-11-29"), "day:2026-11-28": change("move task", task=letter, day="2026-11-28"),
                           "day:2026-12-05": change("move task", task=letter, day="2026-12-05"), "length:15": change("move task", task=letter, minutes=15)}.items():
            found = []
            for here in (True, False):
                (self.home.parent / "day/days.json").unlink(missing_ok=True)
                resume.begin(self.home, self.LETTER, self.now)
                resume.change_line(self.home, self.LETTER, "half a page", self.now)
                if here:
                    task = home.read_home(self.vault, self.now, kit_dir=self.tmp / "kits", state_dir=self.home).tasks[self.LETTER]
                    changes.change(self.vault, task, what, self.home, self.now)
                    ready = changes.to_prepare(self.home, self.LETTER, ["French"], changes.day_of(what), self.now)
                else:
                    one = self.answer(card)["changes"][0]
                    ready = self.accept(one)["prepare"]
                found.append((self.place(), planned_days(self.home.parent), ready))
                if here:
                    changes.undo(self.vault, self.home, self.now)
                else:
                    self.back(one)
                self.assertEqual((self.place(), self.text("letter")), (tomorrow, before), what)
            self.assertEqual(found[0], found[1], what)
        self.assertEqual(self.accept(*self.answer(change("new task", text="Ask Marie", project="French", day="2026-11-29"))["changes"])["prepare"],
                         [f"task:{tasks.tasks_folder(self.vault)}/Ask Marie.md"])

    def test_taking_back_gives_the_start_back_only_when_nothing_else_ends_it(self):
        t(self.vault, "letter", scheduled="2026-11-28", projects=("French",))
        self.answer()
        letter = self.label["letter"]
        resume.begin(self.home, self.LETTER, self.now)
        resume.change_line(self.home, self.LETTER, "half a page", self.now)
        first = self.answer(change("move task", task=letter, day="2026-12-01"))["changes"][0]
        self.accept(first)
        self.answer()  # its label is another one now
        second = self.answer(change("move task", task=self.label["letter"], day="2026-12-02"))["changes"][0]
        self.accept(second)
        self.back(first)
        self.assertEqual(self.place(), (False, "half a page"))  # the other card still moves it away
        self.back(second)
        self.assertEqual(self.place(), (True, "half a page"))
        self.answer()
        # He stopped with a line of his own meanwhile: that counts.
        one = self.answer(change("move task", task=self.label["letter"], day="2026-12-01"))["changes"][0]
        self.accept(one)
        resume.begin(self.home, self.LETTER, self.now + timedelta(minutes=5))
        resume.stop(self.home, "the last line is missing", self.now + timedelta(minutes=9))
        self.back(one)
        self.assertEqual(self.place(), (False, "the last line is missing"))
        # Another one was started since: it stays the started one.
        resume.begin(self.home, self.LETTER, self.now)
        one = self.answer(change("task done", task=self.label["letter"]))["changes"][0]
        self.accept(one)
        resume.begin(self.home, "task:Tasks/photos.md", self.now)
        self.back(one)
        self.assertEqual((self.place()[0], self.place("task:Tasks/photos.md")[0]), (False, True))

    def test_a_started_task_that_is_renamed_stays_started(self):
        self.answer()
        resume.begin(self.home, self.LETTER, self.now)
        resume.change_line(self.home, self.LETTER, "half a page", self.now)
        name = self.answer(change("rename task", task=self.label["letter"], text="Cover letter"))["changes"][0]
        self.accept(name)
        self.assertEqual((self.place(), self.place("task:Tasks/Cover letter.md")), ((False, None), (True, "half a page")))
        self.answer()
        done = self.answer(change("task done", task=self.label["Cover letter"]))["changes"][0]
        self.accept(done)
        self.assertEqual(self.place("task:Tasks/Cover letter.md"), (False, None))
        self.back(name)  # below a finished one: the other card stands
        self.assertEqual(self.place(), (False, None))
        self.back(done)
        self.assertEqual(self.place(), (True, "half a page"))

    def test_he_never_sees_the_labels_of_the_prompt(self):
        self.answer()
        letter = self.label["letter"]
        reply = {"say": f"«letter» ({letter}) goes, {letter} too, and P1. Line T99 (T99) stays.", "drop": [], "changes": [change("let go task", task=letter, why=f"{letter} is done.")]}
        asked = {"talk": "1", "who": "chatgpt", "said": [{"me": True, "text": "x"}], "waiting": [{"id": "x", "kind": "remember", "head": "To remember"}]}
        found = talk.answer(self.vault, asked, Model(reply), self.state, now=self.now, home_dir=self.home)
        self.assertEqual((found["say"], found["changes"][0]["why"]), ("«letter» goes, “letter” too, and “To remember”. Line T99 (T99) stays.", "“letter” is done."))

    def test_renaming(self):
        goals.save_link(self.home, "French", ["Work"])
        self.answer()
        found = self.answer(change("rename task", task=self.label["letter"], text="Write l’abbé's letter"), change("rename goal", goal="French", text="Speak French"))["changes"]
        before = digest(self.vault)
        self.assertEqual(self.accept(*found)["failed"], [])
        self.assertFalse((self.vault / "Tasks/letter.md").exists())
        titles = [row["title"] for row in self.answer()["changes"]] or list(self.label)
        self.assertIn("Write l’abbé's letter", titles)
        self.assertEqual(goals.load_links(self.home)["Speak French"], ["Work"])
        for one in found:
            self.back(one)
        self.assertEqual((digest(self.vault), goals.load_links(self.home)), (before, {"French": ["Work"]}))
        # Only Obsidian can change links along.
        self.accept(*[c for c in found if c["kind"] == "rename goal"])
        self.answer()
        (self.vault / "Daily/x.md").write_text("See [[Tasks/letter|it]].\n")
        self.assertEqual(self.answer(change("rename task", task=self.label["letter"], text="Other"))["changes"], [])
        self.assertIn("Other notes link", self.accept(found[0])["failed"][0])

    def test_the_first_goals_note(self):
        self.note.unlink()
        found = self.answer(change("whole goal", goal="French", text="Speak."), change("add to goal", goal="French", text="x"))
        self.assertEqual((len(found["changes"]), bool(found["left_out"])), (1, True))
        self.accept(*found["changes"])
        self.assertEqual(self.note.read_text(), "# Goals\n\n## French\nSpeak.\n")
        self.back(found["changes"][0])
        self.assertFalse(self.note.exists())

    # Whole goals

    def test_a_whole_goal_is_one_card_with_its_first_task(self):
        found = self.answer(change("whole goal", goal="Chess", text="I like it.", there_when="I win.", milestones=["Learn an opening"], step="Find the board", day="2026-11-29", time="10:00", minutes=20))
        one = found["changes"][0]
        self.assertEqual((one["head"], [(p["name"], p["lines"]) for p in one["parts"]]), ("Chess · a new goal", [
            ("WHY", ["I like it."]), ("THERE WHEN", ["I win."]), ("MILESTONES", ["Learn an opening"]), ("FIRST STEP", ["Find the board", "SUN 29 NOV · 10:00 · 20 min"])]))
        before = digest(self.vault)
        self.assertEqual(self.accept(one)["failed"], [])
        view = home.read_home(self.vault, self.now, kit_dir=self.tmp, state_dir=self.home).view
        chess = next(g for g in view["goals"]["rows"] if g["name"] == "Chess")
        self.assertEqual((chess["next"]["title"], chess["milestones"]), ("Find the board", [{"text": "Learn an opening", "done": False}]))
        self.back(one)
        self.assertEqual(digest(self.vault), before)
        # Both or neither: the step's name was taken in the meantime.
        (self.vault / tasks.tasks_folder(self.vault)).mkdir(parents=True, exist_ok=True)
        (self.vault / tasks.tasks_folder(self.vault) / "Find the board.md").write_text("mine")
        before = digest(self.vault)
        self.assertEqual((self.accept(one)["done"], digest(self.vault)), ([], before))

    def test_a_step_that_does_not_fit_does_not_cost_the_goal(self):
        for bad in ({"step": "letter"}, {"step": "Go", "day": "2026-11-01"}, {"step": "Go", "minutes": 3}):
            one = self.answer(change("whole goal", goal="Chess", text="I like it.", **bad))["changes"][0]
            self.assertEqual((one["step"], [p["name"] for p in one["parts"]]), (None, ["WHY"]))

    def test_a_card_is_worked_on_in_place(self):
        goal, other = self.answer(change("whole goal", goal="Chess", text="One."), change("whole goal", goal="Go", text="x"))["changes"]
        said = self.answer(change("understood", points=["One."]))["changes"][0]
        waiting = [said, goal, other]
        found = self.answer(change("whole goal", goal="chess", text="Two."), change("understood", points=["Two."]), change("whole goal", goal="Go", text="x"), waiting=waiting)
        self.assertEqual([(c["head"].split(" ")[0], c["instead"]) for c in found["changes"]], [("chess", goal["id"]), ("What", said["id"]), ("Go", other["id"])])
        line = self.answer(change("add to goal", goal="French", text="Twice."))["changes"][0]
        self.assertEqual(self.answer(change("add to goal", goal="French", text="Twice."), waiting=[line])["changes"], [])
        self.assertEqual(self.answer(change("add to goal", goal="French", text="Once."), waiting=[line], drop=["P1"])["changes"][0]["instead"], line["id"])

    # Tasks under a goal

    def under(self, goal):
        view = home.read_home(self.vault, self.now, kit_dir=self.tmp, state_dir=self.home).view
        return next((g["open"], [(x["title"], x["when"]) for x in g["tasks"]], g["projects"]) for g in view["goals"]["rows"] if g["name"] == goal)

    def test_tasks_are_put_under_a_goal_with_one_card(self):
        t(self.vault, "odd", extra="projects: French # mine\n")
        self.answer()
        at, before = self.label, digest(self.vault)
        every = [at[name] for name in ("photos", "letter", "drill", "odd")]
        one = self.answer(change("tasks of goal", goal="Choose a field", tasks=[*every, "T99", every[0]]))["changes"][0]
        self.assertEqual((one["head"], one["parts"][0]["lines"], digest(self.vault)), ("Choose a field · its tasks", ["photos", "letter"], before))
        self.assertTrue(one["more"].endswith("drill, odd."), one["more"])
        self.assertEqual(self.accept(one)["failed"], [])
        self.assertEqual(self.under("Choose a field"), (2, [("photos", "THU 26 NOV"), ("letter", "")], ["Choose a field"]))
        self.assertIn("letter", dict(self.under("French")[1]))  # it stays there as well
        self.answer(change("tasks of goal", goal="Choose a field", tasks=every[:2]))
        self.assertIn("- Choose a field | tasks under it: ", self.prompt)
        self.assertNotIn("Choose a field | tasks under it: none", self.prompt)
        self.assertEqual(self.answer(change("tasks of goal", goal="Choose a field", tasks=every[:2]))["changes"], [])
        self.back(one)
        self.assertEqual(digest(self.vault), before)
        (self.vault / "Tasks/letter.md").write_text((self.vault / "Tasks/letter.md").read_text() + "Mine.\n")
        changed = digest(self.vault)
        self.assertEqual((self.accept(one)["done"], digest(self.vault)), ([], changed))  # all or nothing

    def test_a_goal_without_a_project_gets_one_and_keeps_its_own(self):
        goals.save_link(self.home, "Choose a field", [])  # NO PROJECT YET
        goals.save_link(self.home, "French", ["Anki Recovery", "French"])
        self.answer()
        found = self.answer(change("tasks of goal", goal="Choose a field", tasks=[self.label["photos"]]), change("tasks of goal", goal="French", tasks=[self.label["photos"]]),
                            change("new task", text="Ask Marie", project="Choose a field"))["changes"]
        self.assertEqual([c.get("project") or c["each"][0]["project"] for c in found], ["Choose a field", "French", "Choose a field"])
        self.assertEqual(self.accept(*found[::2])["failed"], [])
        self.assertEqual((goals.load_links(self.home)["Choose a field"], self.under("Choose a field")[0]), (["Choose a field"], 2))

    def test_the_card_of_a_goal_is_replaced_in_place(self):
        self.answer()
        one = self.answer(change("tasks of goal", goal="Choose a field", tasks=[self.label["photos"]]))["changes"][0]
        more = self.answer(change("tasks of goal", goal="Choose a field", tasks=[self.label["photos"], self.label["letter"]]), waiting=[one])["changes"][0]
        self.assertEqual((more["instead"], len(more["each"])), (one["id"], 2))

    # The line on home

    def asks(self, days=0):
        view = home.read_home(self.vault, self.now + timedelta(days=days), kit_dir=self.tmp, state_dir=self.home).view
        return [(g["name"], g["ask"]["why"], g["ask"]["milestone"]) for g in view["goals"]["rows"] if g["ask"]]

    def test_a_quiet_goal_is_asked_about_once_in_three_weeks(self):
        self.assertEqual([self.asks(0), self.asks(20)], [[], []])
        self.assertEqual(self.asks(21), [("French", "quiet", "")])  # one at a time
        home.goal_answered(self.vault, "French", self.home, self.now + timedelta(days=21))
        self.assertEqual([self.asks(21), self.asks(41)], [[("Choose a field", "quiet", "")]] * 2)
        t(self.vault, "spoke", status="done", completed="2026-12-30", projects=("French",))
        self.assertEqual(self.asks(45), [("Choose a field", "quiet", "")])  # French moved 13 days before
        home.goal_answered(self.vault, "Choose a field", self.home, self.now + timedelta(days=45))
        self.assertEqual([self.asks(45), self.asks(53)], [[], [("French", "quiet", "")]])

    def test_a_milestone_that_was_reached_is_asked_about_once(self):
        self.assertEqual(self.asks(), [])  # what was reached before is old news
        rev = home.read_home(self.vault, self.now, kit_dir=self.tmp, state_dir=self.home).view["goals"]["rev"]
        one = {"id": "m", "kind": "milestone reached", "head": "French", "goal": "French", "line": "A first interview", "rev": rev}  # as home sends it
        self.assertEqual(self.accept(one)["done"], ["m"])
        self.assertEqual(self.asks(), [("French", "reached", "A first interview")])
        self.back(one)
        self.assertEqual((self.asks(), self.note.read_text()), ([], NOTE))
        self.accept(one)
        home.goal_answered(self.vault, "French", self.home, self.now)
        self.assertEqual(self.asks(), [])
        self.back(one)
        self.asks()
        self.note.write_text(NOTE.replace("[ ] A first", "[x] A first"))  # in Obsidian
        self.assertEqual(self.asks(), [("French", "reached", "A first interview")])
        with self.assertRaises(Told):
            home.goal_answered(self.vault, "Chess", self.home, self.now)


if __name__ == "__main__":
    with reuse_reads():
        unittest.main()

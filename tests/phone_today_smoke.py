#!/usr/bin/env python3
"""Today on the phone (ADR 0027): its own scripts and the laptop's engine on one folder, as Syncthing would keep it."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from ai_system import change, day, home, phone, prepare, resume
from ai_system.daybook import State
from ai_system.reminders import planned_days
from home_smoke import named_fields, t
from same_vault import reuse_reads
from tasknotes_reader_smoke import NOW, digest, empty_vault

SCRIPT = (Path(__file__).resolve().parents[1] / "phone-catch/today.js").read_text(encoding="utf-8")
SET = {"fits": True, "question": "Racontez.", "words": [{"hint": f"h{n}", "say": f"mot {n}"} for n in range(3)], "begin": "Alors…", "example": "Alors, voilà."}


def js(expression: str, **given):
    """Runs the phone's script; `sh` is the phone's shell: Android has mksh."""
    lines = ["import * as std from 'std';", "globalThis.sh = c => { const p = std.popen('mksh -c ' + sq(c), 'r'); const o = p.readAsString(); p.close(); return o };",
             f"std.evalScript({json.dumps(SCRIPT)});", *(f"globalThis.{k} = {json.dumps(v)};" for k, v in given.items()),
             f"print(JSON.stringify((() => {{ {expression} }})() ?? null));"]
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8") as file:
        file.write("\n".join(lines))
        file.flush()
        done = subprocess.run(["qjs", "-m", file.name], capture_output=True, text=True, timeout=20, env={"PATH": __import__("os").environ["PATH"], "TZ": "UTC"})
    if done.returncode:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout.splitlines()[-1])


class Model:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def propose(self, prompt):
        self.asked.append(prompt)
        return self.replies.pop(0)


class Today(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.vault = named_fields(empty_vault(self.tmp / "Daniil's vault"))
        self.state, self.now, self.keys = self.tmp / "state/home", NOW, []
        (self.vault / "Perseverance/Catch").mkdir(parents=True)
        (self.vault / "Perseverance/Goals.md").write_text("# Goals\n## French\nAround B1.\n")
        t(self.vault, "dentist", scheduled="2026-11-28T12:00", estimate=30)
        t(self.vault, "speak", projects=("French",), estimate=5)
        t(self.vault, "drill", scheduled="2026-11-20", extra="recurrence: 'FREQ=DAILY'\n")

    # The laptop

    def read(self):
        return home.read_home(self.vault, self.now, kit_dir=self.tmp / "kits", state_dir=self.state)

    def laptop(self, minutes=0):
        """The panel is opened, or ten minutes are over."""
        self.now += timedelta(minutes=minutes)
        taken = phone.take(self.vault, self.now, self.state, lambda: home.read_snapshot(self.vault, self.now, state_dir=self.state))
        found = self.read()
        phone.tell(self.vault, found.view, found.tasks, found.kits, self.now, self.state)
        return taken

    def told(self):
        return json.loads((self.vault / "Perseverance/Phone/tasks.json").read_text())

    def note(self, name):
        return (self.vault / f"Tasks/{name}.md").read_text()

    # The phone

    def seen(self, minutes=0):
        found = js("const f = parse(sh(readCommand(root))); return {...present(f.plan, f.changes, now), changes: f.changes, refused: f.plan.refused, taken: f.plan.taken}",
                   root=str(self.vault / "Perseverance/Catch"), now=self.at(minutes))
        return {**found, "titles": {r["title"]: r["day"] for r in found["rows"]}}

    def at(self, minutes):
        return int((self.now + timedelta(minutes=minutes)).timestamp() * 1000)

    def does(self, what, name="", minutes=0, **more):
        """One thing on the phone. `name`: the task, as the phone knows it."""
        row = next((r for r in self.told()["rows"] if r["title"] == name), {})
        given = {"version": 1, "what": what, **({"id": row["id"], "rev": row["rev"], "title": name} if row else {}), **more}
        key = js("const k = newKey(now, last); const out = sh(writeCommand(root, k, {...change, at: localTime(now)})); return out.includes('OK') ? k : ''",
                 root=str(self.vault / "Perseverance/Catch"), now=self.at(minutes), last=self.keys[-1] if self.keys else "", change=given)
        self.assertTrue(key)
        self.keys.append(key)
        return key

    def test_the_phone_gets_the_open_tasks_and_nothing_twice(self):
        self.laptop()
        rows = {r["title"]: r for r in self.told()["rows"]}
        self.assertEqual(set(rows), {"dentist", "speak"})  # repeating ones stay with TaskNotes
        self.assertEqual((rows["dentist"]["day"], rows["dentist"]["time"], rows["speak"]["day"]), ("2026-11-28", "12:00", ""))
        self.assertNotIn("PRIVATE", json.dumps(self.told()))
        found = self.read()
        self.assertFalse(phone.tell(self.vault, found.view, found.tasks, found.kits, self.now, self.state))
        self.assertFalse(phone.tell(self.vault, {**found.view, "state": "incomplete"}, {}, {}, self.now, self.state))
        self.assertEqual(self.seen()["titles"], {"dentist": "2026-11-28", "speak": ""})

    def test_what_he_does_counts_there_at_once_and_here_once(self):
        self.laptop()
        before = digest(self.vault / "Tasks")
        self.does("done", "dentist", 5)
        self.does("day:2026-11-29", "speak", 6)
        self.assertEqual(self.seen(7)["titles"], {"speak": "2026-11-29"})
        self.assertEqual(digest(self.vault / "Tasks"), before)  # the phone changes no note
        self.assertEqual(self.laptop(60), 2)
        self.assertIn('completedDate: "2026-11-28"', self.note("dentist"))
        self.assertIn('planned: "2026-11-29"', self.note("speak"))
        self.assertEqual(planned_days(self.state.parent), ["2026-11-29"])
        after = digest(self.vault / "Tasks")
        self.assertEqual((self.laptop(10), digest(self.vault / "Tasks")), (0, after))
        self.assertEqual((self.seen()["taken"], self.seen()["titles"]), (self.keys, {"speak": "2026-11-29"}))
        js("sh(forgetCommand(root, keys))", root=str(self.vault / "Perseverance/Catch"), keys=[*self.keys, "../../x"])
        self.assertEqual(list((self.vault / "Perseverance/Phone/changes").glob("*")), [])
        self.assertEqual((self.laptop(10), self.told()["taken"]), (0, []))

    def test_one_task_changed_several_times_on_the_way(self):
        self.laptop()
        self.does("day:2026-11-28T19:00", "speak", 1)
        self.does("day:2026-11-30", "speak", 2)
        self.laptop(5)
        self.assertIn('planned: "2026-11-30T19:00"', self.note("speak"))  # the second one knows what the first did
        for n, what in enumerate(("day:2026-11-28T19:00", "day:2026-11-30", "no-day", "done")):
            self.does(what, "speak", n)
        self.assertEqual(self.laptop(30), 4)
        self.assertEqual(self.told()["refused"], {})
        self.assertIn("completedDate", self.note("speak"))
        self.assertNotIn("planned", self.note("speak"))

    def test_finished_late_in_the_evening_belongs_to_that_evening(self):
        self.now = NOW.replace(hour=23)
        self.laptop()
        self.does("done", "speak", 150)  # half past one
        self.laptop(60 * 20)
        self.assertIn('completedDate: "2026-11-28"', self.note("speak"))

    def test_taken_back_before_and_after_the_laptop_saw_it(self):
        self.laptop()
        before = {name: self.note(name) for name in ("dentist", "speak")}
        self.does("undo", of=self.does("done", "dentist", 1), minutes=2)
        self.assertIn("dentist", self.seen(3)["titles"])
        self.assertEqual((self.laptop(5), self.note("dentist")), (2, before["dentist"]))
        key = self.does("let-go", "speak", 1)
        self.laptop(5)
        self.assertIn("archived", self.note("speak"))
        self.does("undo", of=key)
        self.laptop(5)
        self.assertEqual(self.note("speak"), before["speak"])
        self.assertFalse((self.state / "change.json").exists())  # UNDO on the laptop never means one of these
        key = self.does("done", "speak")
        self.laptop(5)
        (self.vault / "Tasks/speak.md").write_text(self.note("speak") + "more\n")
        undo = self.does("undo", of=key, title="speak")
        self.laptop(5)
        self.assertIn("changed since", self.told()["refused"][undo]["why"])
        self.assertTrue(self.note("speak").endswith("more\n"))

    def test_an_undo_that_arrives_first_waits(self):
        self.laptop()
        key = self.does("done", "dentist", 1)
        undo = self.does("undo", of=key, minutes=2)
        folder, before = self.vault / "Perseverance/Phone/changes", self.note("dentist")
        (folder / f"{key}.json").rename(self.tmp / "late")
        self.assertEqual((self.laptop(3), self.told()["taken"]), (0, []))
        (self.tmp / "late").rename(folder / f"{key}.json")
        self.assertEqual((self.laptop(3), self.note("dentist"), self.told()["taken"]), (2, before, [key, undo]))

    def test_a_note_changed_on_the_laptop_is_left_alone(self):
        self.laptop()
        self.does("day:2026-11-30", "dentist", 1)
        change.change(self.vault, self.read().tasks["task:Tasks/dentist.md"], "length:45", self.state, self.now)
        before = self.note("dentist")
        self.laptop(5)
        self.assertEqual(self.note("dentist"), before)
        [no] = self.seen()["refused"].values()
        self.assertEqual((no["title"], "left it alone" in no["why"]), ("dentist", True))
        self.does("done", "dentist", 1)  # the phone knows the note as it is now
        change.change(self.vault, self.read().tasks["task:Tasks/speak.md"], "done", self.state, self.now)
        self.does("done", "speak", 2)  # done on both: they agree
        self.does("let-go", "speak", 3)
        self.laptop(5)
        self.assertIn("completedDate", self.note("dentist"))
        self.assertEqual([no["why"] for no in self.told()["refused"].values()][-1], "It is not open any more.")
        self.assertEqual(len(self.told()["refused"]), 2)

    def test_nothing_but_the_known_changes_is_done(self):
        self.laptop()
        folder, before = self.vault / "Perseverance/Phone/changes", digest(self.vault / "Tasks")
        for what in ("length:5", "day:2026-11-30 done", "day:2020-01-01", "delete", "add-tag:x"):
            self.does(what, "dentist")
        self.does("done", id="note:Goals.md", rev="x")
        for name, text in (("1795867200000-aaaa.json", "{"), ("1795867200000-bbbb.json", "[]"), ("evil.json", '{"version":1,"what":"done","at":"2026-11-28T12:00:00+00:00"}'),
                           ("1795867200000-cccc.json", '{"version":1,"what":"done","at":"never"}')):
            (folder / name).write_text(text)
        self.laptop(5)
        self.assertEqual(digest(self.vault / "Tasks"), before)
        self.assertEqual(len(self.told()["refused"]), 5)

    def test_rest_goes_both_ways_and_ends_with_the_night(self):
        self.laptop()
        self.does("rest", minutes=1)
        self.assertTrue(self.seen(2)["resting"])
        self.laptop(5)
        self.assertTrue(resume.resting(self.state, self.now) and self.seen()["resting"])
        self.does("wake", minutes=1)
        self.assertFalse(self.seen(2)["resting"])
        self.laptop(5)
        self.assertFalse(resume.resting(self.state, self.now))
        self.does("rest", minutes=1)
        self.assertFalse(self.seen(60 * 24)["resting"])
        self.laptop(60 * 24)
        self.assertFalse(resume.resting(self.state, self.now))

    def test_a_few_things_to_say_are_prepared_and_used_once(self):
        questions, state = State(self.tmp / "state/day"), lambda: prepare.load(self.state)

        def one(*replies):
            model = Model(*replies)
            return day.prepare_for_phone(self.vault, model, questions, now=self.now, home_dir=self.state)["made"], model.asked
        self.assertEqual(one(), (False, []))  # he has not said yes to French
        prepare.allow(self.state, "French", True)
        for n in range(3):
            made, [prompt] = one({**SET, "question": f"Question {n}"})
            self.assertTrue(made)
        self.assertIn("Around B1.", prompt)
        self.assertIn("Question 1", prompt)  # not again
        self.assertEqual(one(), (False, []))
        self.laptop()
        first = self.told()["sets"][0]
        self.assertEqual((len(self.told()["sets"]), first["id"], first["question"]), (3, "task:Tasks/speak.md", "Question 0"))
        self.does("said", key=first["key"], missing="mot 1, être en retard", minutes=1)
        self.assertEqual([s["question"] for s in self.seen(2)["sets"]], ["Question 1", "Question 2"])
        self.laptop(5)
        self.assertEqual(state()["missing"]["French"], ["mot 1", "être en retard"])
        self.assertEqual(len(self.told()["sets"]), 2)
        self.does("done", "speak")  # its questions go with it
        self.laptop(5)
        self.assertEqual(self.told()["sets"], [])
        prepare.allow(self.state, "French", False)
        self.assertEqual(state()["phone"], {})

    def test_what_is_not_said_aloud_is_asked_about_once(self):
        questions = State(self.tmp / "state/day")
        prepare.allow(self.state, "French", True)
        model = Model({"fits": False})
        self.assertFalse(day.prepare_for_phone(self.vault, model, questions, now=self.now, home_dir=self.state)["made"])
        self.assertIsNone(prepare.phone_wants(prepare.load(self.state), self.read().tasks))

    # The deck and the hand

    def test_the_deck_begins_with_what_is_for_now(self):
        def row(id, time, minutes=30, day="2026-11-28"):
            return {"id": id, "day": day, "time": time, "minutes": minutes}
        rows = [row("past", "09:00"), row("no time", ""), row("later", "19:00"), row("soon", "12:30"), row("now", "12:00"), row("tomorrow", "12:00", day="2026-11-29"), row("loose", "", day="")]
        order = js("return [deck(rows, now).map(r => r.id), smaller(rows, small, now).map(r => r.id), smaller(rows, small, now, 'tomorrow').map(r => r.id)]", rows=rows, now=self.at(0), small=[{"id": i, "whole": True} for i in ("loose", "now", "gone", "tomorrow")])
        self.assertEqual(order, [["now", "soon", "later", "no time", "past"], ["loose"], ["tomorrow", "loose"]])

    def test_tomorrow_is_after_he_has_slept(self):
        late = int(datetime.fromisoformat("2026-11-29T01:30+00:00").timestamp() * 1000)
        self.assertEqual(js("return [tomorrow(now, 240, ''), tomorrow(late, 240, ''), tomorrow(late, 240, '2026-11-29')]", now=self.at(0), late=late),
                         ["2026-11-29", "2026-11-29", "2026-11-30"])

    def test_the_hand_knows_a_shake_from_a_twist_from_a_walk(self):
        found = js("""
          const w = (t, p) => Math.sin(2 * Math.PI * t / p), out = {};
          const moves = {
            still: t => [[0, 0, 0], [0, 0, 9.8], [0, 0, 0]],
            walk: t => [[4 * w(t, 500), 9 * w(t, 500), 6 * w(t, 250)], [0, 6, 7], [120 * w(t, 1000), 90 * w(t, 1000), 60]],
            run: t => [[5, 11 * w(t, 350), 3], [0, 6, 7], [200 * w(t, 700), 0, 0]],
            shake: t => t < 900 ? [[22 * w(t, 220), 3, 2], [0, 3, 9], [80 * w(t, 220), 20, 90]] : [[0, 0, 0], [0, 3, 9], [0, 0, 0]],
            wild: t => t < 900 ? [[24 * w(t, 240), 3, 2], [0, 3, 9], [80, 420 * w(t, 240), 90]] : [[0, 0, 0], [0, 3, 9], [0, 0, 0]],
            twist: t => t < 420 ? [[4, 3, 1], [0, 3, 9], [30, 450 * w(t, 420), 20]] : [[0, 0, 0], [0, 3, 9], [0, 0, 0]],
            turned: t => t < 200 ? [[2, 1, 1], [0, 3, 9], [10, 400, 10]] : [[0, 0, 0], [0, 9, 3], [0, 0, 0]],
            face: t => [[0, 0, 0], [0, .4, -9.7], [0, 0, 0]] };
          for (const name in moves) { const hand = Hand(); out[name] = []; for (let t = 1000; t < 4000; t += 16) { const did = hand(t, ...moves[name](t - 1000)); if (did) out[name].push(did) } }
          return out""")
        self.assertEqual(found, {"still": [], "walk": [], "run": [], "shake": ["shake"], "wild": ["shake"], "twist": ["twist"], "turned": [], "face": ["down"]})


if __name__ == "__main__":
    with reuse_reads():
        unittest.main()

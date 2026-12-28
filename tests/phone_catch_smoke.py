#!/usr/bin/env python3
"""Phone capture (change 0018): runs the real Tasker scripts in QuickJS against a real folder."""
from __future__ import annotations

import base64
import gzip
import importlib.util
import json
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from ai_system import catch, settings

PHONE = Path(__file__).resolve().parents[1] / "phone-catch"
spec = importlib.util.spec_from_file_location("phone_catch_build", PHONE / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

# Tasker's functions, as its scripting guide describes them.
TASKER = """
import * as std from 'std';
const G = %(globals)s, said = [];
globalThis.global = n => G[n];
globalThis.setGlobal = (n, v) => { G[n] = v };
globalThis.flashLong = s => said.push(s);
globalThis.prompt = () => %(answer)s;
globalThis.writeFile = (p, t, a) => { if (%(broken)s) return false; const f = std.open(p, a ? 'a' : 'w'); if (!f) return false; f.puts(t); f.close(); return true };
globalThis.shell = (c, root, s) => { const p = std.popen(c.replaceAll('/sdcard', %(sdcard)s), 'r'); const o = p.readAsString(); return p.close() === 0 ? o : undefined };
Object.assign(globalThis, %(locals)s);
std.evalScript(%(script)s);
print(JSON.stringify({G, said}));
"""


def run(script: str, sdcard: Path, *, globals=None, locals=None, answer=None, broken=False) -> dict:
    js = json.dumps
    source = TASKER % {"globals": js(globals or {}), "locals": js(locals or {}), "answer": js(answer), "broken": js(broken),
                       "sdcard": js(str(sdcard)), "script": js((PHONE / script).read_text(encoding="utf-8"))}
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8") as file:
        file.write(source)
        file.flush()
        done = subprocess.run(["qjs", "-m", file.name], capture_output=True, text=True, encoding="utf-8", timeout=20)
    if done.returncode:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout.splitlines()[-1])


class PhoneCatch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.sdcard = Path(folder.name)
        self.vault = self.sdcard / "Documents" / "Daniil's vault"
        (self.vault / "Perseverance").mkdir(parents=True)
        (self.vault / "Perseverance/Goals.md").write_text("goals")
        self.root = self.vault / "Perseverance/Catch"

    def save(self, **locals):
        (self.root / "thoughts").mkdir(parents=True, exist_ok=True)
        return run("save.js", self.sdcard, globals={"CatchRoot": str(self.root), "CatchState": "saving"}, locals=locals)["G"]["CatchState"]

    def thoughts(self):
        return [json.loads(p.read_text(encoding="utf-8")) for p in self.root.glob("thoughts/*.json")]

    def test_saves_the_exact_text(self):
        text = "« Je suis plein » ?\n50%off \"quoted\" it's $HOME `id` \\n Вещи 🙂"
        self.assertEqual(self.save(catch_text=text), "caught")
        [thought] = self.thoughts()
        self.assertEqual(thought["text"], text)
        self.assertIs(thought["private"], False)
        self.assertRegex(thought["created_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertEqual([p.name for p in (self.root / "thoughts").iterdir()], [thought["id"] + ".json"])

    def test_private_is_recorded_before_anything_can_read_it(self):
        self.assertEqual(self.save(catch_text="mine", catch_private="true"), "private")
        self.assertIs(self.thoughts()[0]["private"], True)

    def test_same_text_twice_is_two_thoughts(self):
        self.save(catch_text="again")
        self.save(catch_text="again")
        self.assertEqual(len({t["id"] for t in self.thoughts()}), 2)

    def test_never_says_caught_without_a_file(self):
        missing = {"CatchRoot": str(self.sdcard / "gone")}
        for case in ({"globals": missing}, {"globals": {"CatchRoot": str(self.root)}, "broken": True}):
            self.assertEqual(run("save.js", self.sdcard, locals={"catch_text": "x"}, **case)["G"]["CatchState"], "failed")
        self.assertEqual(run("save.js", self.sdcard, locals={"catch_text": "x"})["G"]["CatchState"], "setup")
        self.assertEqual(self.save(catch_text="  \n"), "edit")
        self.assertEqual(self.thoughts(), [])

    def test_setup_finds_the_vault_and_leaves_no_probe(self):
        result = run("setup.js", self.sdcard)
        self.assertEqual(result["G"].get("CatchRoot"), str(self.root), result["said"])
        self.assertEqual([p.name for p in self.root.iterdir()], ["thoughts"])

    def test_setup_asks_when_unsure_and_refuses_a_wrong_folder(self):
        other = self.sdcard / "Old vault/Perseverance"
        other.mkdir(parents=True)
        (other / "Goals.md").write_text("old")
        self.assertEqual(run("setup.js", self.sdcard, answer=str(self.vault) + "/")["G"].get("CatchRoot"), str(self.root))
        for answer in (None, str(self.sdcard / "Documents")):
            self.assertNotIn("CatchRoot", run("setup.js", self.sdcard, answer=answer)["G"])

    def list(self, *commands, also="null"):
        """thoughts.js against the real folder: run the commands, then read and parse; `also` is a JS expression."""
        js = json.dumps
        source = ("import * as std from 'std';\nstd.evalScript(" + js((PHONE / "thoughts.js").read_text(encoding="utf-8")) + ");\n"
                  "const sh = c => { const p = std.popen(c, 'r'); const o = p.readAsString(); p.close(); return o };\n"
                  "const said = " + js(list(commands)) + ".map(([id, kind]) => sh(markCommand(" + js(str(self.root)) + ", id, kind)));\n"
                  "print(JSON.stringify({said, rows: parse(sh(readCommand(" + js(str(self.root)) + "))), also: " + also + "}));")
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8") as file:
            file.write(source)
            file.flush()
            done = subprocess.run(["qjs", "-m", file.name], capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_list_marks_and_deletion_agree_with_the_laptop(self):
        for text, private in (("a « b »\nc 'd'", "false"), ("mine", "true"), ("later", "false")):
            self.save(catch_text=text, catch_private=private)
        laptop = catch.Store(self.vault)
        ids = {t.text: t.id for t in laptop.thoughts()}
        catch.answer_waiting(laptop, catch.State(self.sdcard / "state"),
                             type("Model", (), {"propose": lambda self, text: {"lead": "« oui »", "why": "x\ny"}})())
        (self.root / "thoughts/half.json").write_text('{"id":')
        count = lambda: run("count.js", self.sdcard, globals={"CatchRoot": str(self.root)})["G"]["CatchNew"]
        self.assertEqual(count(), "2")
        rows = {r["text"]: r for r in self.list()["rows"]}
        self.assertEqual({t: r["state"] for t, r in rows.items()}, {"a « b »\nc 'd'": "ready", "mine": "private", "later": "ready"})
        self.assertEqual(rows["later"]["answer"]["why"], "x\ny")
        result = self.list([ids["later"], "read"], [ids["mine"], "deleted"])
        self.assertEqual(result["said"], ["OK\n", "OK\n"])
        self.assertEqual(sorted(r["state"] for r in result["rows"]), ["read", "ready"])
        self.assertEqual(count(), "1")
        self.assertEqual(laptop.marks(), {"read": {ids["later"]}, "thought": set(), "deleted": {ids["mine"]}})
        self.assertEqual(sorted(t.text for t in laptop.thoughts()), ["a « b »\nc 'd'", "later"])
        self.assertFalse((self.root / f"thoughts/{ids['mine']}.json").exists())

    def test_plans_agree_with_the_laptop(self):
        for text in ("a", "b", "c", "d"):
            self.save(catch_text=text)
        laptop, state = catch.Store(self.vault), catch.State(self.sdcard / "state")
        ids = {t.text: t.id for t in laptop.thoughts()}
        plan = lambda text: {"sure": text != "d", "title": f"Task {text}", "day": "+1", "time": ""}
        model = type("Model", (), {"propose": lambda self, text: {"lead": "x", "why": "y", "plan": plan(text)}})()
        catch.answer_waiting(laptop, state, model)
        states = lambda rows: {r["text"]: (r["state"], r["clash"]) for r in rows}

        def both(*commands):
            phone = self.list(*commands)["rows"]
            view = catch.view(laptop, state)
            self.assertEqual(states(phone), states(view["rows"] + view["earlier"]))
            return states(phone)
        self.assertEqual({t: s for t, (s, _) in both().items()}, {"a": "plan", "b": "plan", "c": "plan", "d": "ready"})
        (self.vault / "TaskNotes/Tasks").mkdir(parents=True)
        (self.vault / "TaskNotes/Tasks/Task b.md").write_text("mine")
        asked = both([ids["a"], "plan.2030-01-02T0900"], [ids["b"], "plan.2030-01-02"], [ids["c"], "thought"], [ids["d"], "plan.someday"])
        self.assertEqual({t: s for t, (s, _) in asked.items()}, {"a": "adding", "b": "adding", "c": "read", "d": "adding"})
        catch.add_plans(laptop, state)
        self.assertEqual(both(), {"a": ("added", ""), "b": ("plan", "Task b"), "c": ("read", ""), "d": ("added", "")})
        self.assertEqual([r["scheduled"] for r in self.list()["rows"] if r["text"] == "a"], ["2030-01-02T09:00"])
        self.assertEqual(both([ids["b"], "plan.2030-01-02.new"])["b"][0], "adding")
        catch.add_plans(laptop, state)
        self.assertEqual(both()["b"][0], "added")

    def test_the_phone_means_the_same_hours_by_morning(self):
        page = (PHONE / "thoughts.html").read_text(encoding="utf-8")  # it works without the laptop, so it has its own
        for name, clock in settings.DEFAULTS["parts"].items():
            self.assertIn(f"'{clock}': '{name.upper()}'", page)

    def test_what_is_picked_on_the_card(self):
        (self.root).mkdir(parents=True)
        now = "new Date(2027, 2, 27, 23, 50).getTime()"  # the clocks change the next night
        row = "{ id: 'x', plan: { day: %s, time: '09:00' } }"
        result = self.list(also="[" + ", ".join([
            f"firstPick({row % repr('2027-03-28')}, {now})", f"firstPick({row % repr('2027-04-09')}, {now})",
            f"firstPick({row % repr('2027-03-26')}, {now})", f"iso(dayAt(1, {now}))", f"iso(dayAt(5, {now}))",
            "planKind({ day: '2027-03-28', time: '09:00' })", "planKind({ day: '2027-03-28', time: '' }, true)",
            "planKind({ day: '', time: '09:00' })", "longWhen('2027-03-28T09:00')"]) + "]")["also"]
        self.assertEqual([(p["day"], p["week"]) for p in result[:3]], [("2027-03-28", 0), ("2027-04-09", 7), ("?", 0)])
        self.assertEqual(result[3:], ["2027-03-28", "2027-04-01", "plan.2027-03-28T0900", "plan.2027-03-28.new",
                                      "plan.someday", "Sunday 28 March, 09:00"])

    def test_an_unreadable_folder_is_not_an_empty_list(self):
        self.assertIsNone(self.list()["rows"])

    def test_project_is_current_and_consistent(self):
        committed = (PHONE / "PerseveranceCatch.prj.xml").read_bytes()
        self.assertEqual(committed, build.build(), "run phone-catch/build.py")
        data = ET.fromstring(committed)
        names = {t.findtext("nme") for t in data.findall("Task")}
        self.assertEqual({a.findtext("code") for a in data.iter("Action")}, {"547", "129", "479"})
        self.assertEqual(data.findall("Profile"), [])
        screens = [json.loads(gzip.decompress(base64.b64decode(s.findtext("lj")))) for s in data.findall("Scene")]
        self.assertEqual([s["name"] for s in screens], data.findtext("Project/scenes").split(","))
        self.assertIsNone(re.search(r"://|%[A-Za-z]|@\{|@@", screens[1]["root"]["children"][0]["content"]))
        tasks = set()

        def walk(node):
            if isinstance(node, dict):
                ids.extend([node["id"]] if "id" in node else [])
                tasks.update([node["task"]] if node.get("type") == "RunTask" else [])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        for screen in screens:
            ids = []
            walk(screen)
            self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(tasks, names)
        # Tasker would replace a %name inside a script before running it.
        for script in ("save.js", "setup.js", "count.js"):
            self.assertIsNone(re.search(r"%[A-Za-z]", (PHONE / script).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()

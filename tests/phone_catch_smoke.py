#!/usr/bin/env python3
"""The phone: catching (change 0018) and the pause (ADR 0021). Runs the real Tasker scripts in QuickJS against a real folder."""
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
from datetime import timedelta
from pathlib import Path

from ai_system import attic, catch, kits, pause, settings
from pause_smoke import KIT, snapshot
from tasknotes_reader_smoke import NOW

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
for (const name of ['flash', 'performTask', 'mediaControl', 'loadApp', 'goHome', 'systemLock'])
  globalThis[name] = (...given) => { said.push(name === 'performTask' ? [given[0], ...given.slice(2, 4).filter(p => p !== '')] : [name, ...given.slice(0, 1)]); return !(name === 'systemLock' && G.NoLock) };
if (%(now)s) Date.now = () => %(now)s;
globalThis.writeFile = (p, t, a) => { if (%(broken)s) return false; const f = std.open(p, a ? 'a' : 'w'); if (!f) return false; f.puts(t); f.close(); return true };
globalThis.shell = (c, root, s) => { const p = std.popen("mksh -c '" + c.replaceAll('/sdcard', %(sdcard)s).replaceAll('/data/data', %(sdcard)s + '/data').replaceAll("'", `'"'"'`) + "'", 'r'); const o = p.readAsString(); return p.close() === 0 ? o : undefined };
// Under this name a text that is evaluated finds them.
globalThis.tk = Object.fromEntries(['global', 'setGlobal', 'flash', 'flashLong', 'performTask', 'mediaControl', 'loadApp', 'goHome', 'systemLock', 'writeFile', 'shell'].map(n => [n, globalThis[n]]));
globalThis.navigator = { userAgent: 'Mozilla/5.0 (Linux; Android 16) Chrome/143.0.0.0 Mobile' };
Object.assign(globalThis, %(locals)s);
std.evalScript(%(script)s);
print(JSON.stringify({G, said}));
"""


def run(script: str, sdcard: Path, *, text=None, globals=None, locals=None, answer=None, broken=False, now=0) -> dict:
    js = json.dumps
    source = TASKER % {"globals": js(globals or {}), "locals": js(locals or {}), "answer": js(answer), "broken": js(broken), "now": js(now),
                       "sdcard": js(str(sdcard)), "script": js(text or (PHONE / script).read_text(encoding="utf-8"))}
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

    def test_a_name_a_link_and_a_sentence_come_back_unchanged(self):
        texts = ["Anytype", "https://example.invalid/tools?ref=a#part", "Est-ce que « ça marche » se dit au téléphone ?"]
        for text in texts:
            self.assertEqual(self.save(catch_text=text), "caught")
        laptop, state = catch.Store(self.vault), catch.State(self.sdcard / "state")
        for text, words in zip(texts, ("anytype", "tools?ref=a#part", "telephone")):
            self.assertEqual([r["text"] for r in catch.find(laptop, state, words)["rows"]], [text])
        self.assertEqual({p.parent.name for p in self.root.rglob("*") if p.is_file()}, {"thoughts"})  # no task, answer or note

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
                  "const sh = c => { const p = std.popen(\"mksh -c '\" + c.replaceAll(\"'\", `'\"'\"'`) + \"'\", 'r'); const o = p.readAsString(); p.close(); return o };\n"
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
        self.assertEqual(laptop.marks(), {"read": {ids["later"]}, "thought": set(), "ask": set(), "settled": set(), "deleted": {ids["mine"]}})
        self.assertEqual(sorted(t.text for t in laptop.thoughts()), ["a « b »\nc 'd'", "later"])
        self.assertFalse((self.root / f"thoughts/{ids['mine']}.json").exists())

    def test_plans_agree_with_the_laptop(self):
        for text in ("a", "b", "c", "d", "https://a.example/x?y#z", "https://a.example see this"):
            self.save(catch_text=text)
        laptop, state = catch.Store(self.vault), catch.State(self.sdcard / "state")
        ids = {t.text: t.id for t in laptop.thoughts()}
        plan = lambda text: {"sure": text != "d", "title": f"Task {text}", "day": "+1", "time": ""}
        model = type("Model", (), {"propose": lambda self, text: {"lead": "x", "why": "y", "plan": plan(text)}})()
        catch.answer_waiting(laptop, state, model, lambda url: "")
        states = lambda rows: {r["text"]: (r["state"], r["clash"]) for r in rows}

        def both(*commands):
            phone = self.list(*commands)["rows"]
            view = catch.view(laptop, state)
            self.assertEqual(states(phone), states(view["rows"] + view["earlier"]))
            return states(phone)
        link, about = "https://a.example/x?y#z", "https://a.example see this"
        seen = {t: s for t, (s, _) in both().items()}
        self.assertEqual((seen.pop(link), seen.pop(about)), ("link", "plan"))
        self.assertEqual(seen, {"a": "plan", "b": "plan", "c": "plan", "d": "ready"})
        self.assertEqual(both([ids[link], "ask"])[link][0], "waiting")
        for text in (link, about):
            self.list([ids[text], "deleted"])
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

    def test_what_was_decided_in_the_attic_shows_on_the_phone(self):
        for text in ("remark", "known?"):
            self.save(catch_text=text)
        laptop, state = catch.Store(self.vault), catch.State(self.sdcard / "state")
        model = type("Model", (), {"propose": lambda self, text: {"lead": "x", "why": "y"}})()
        catch.answer_waiting(laptop, state, model, lambda url: "")
        ids, room = {t.text: t.id for t in laptop.thoughts()}, attic.Attic(laptop, state, catch.add_plans)
        room.decide({"what": "plan", "id": ids["remark"]})
        room.decide({"what": "settle", "id": ids["known?"]})
        self.assertEqual({r["text"]: r["state"] for r in self.list()["rows"]}, {"remark": "added", "known?": "read"})
        room.undo()
        self.assertEqual({r["text"]: r["state"] for r in self.list()["rows"]}, {"remark": "added", "known?": "ready"})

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

    # The pause

    def told(self, *entries, known=KIT, **task):
        pause.tell_phone(self.vault, snapshot(*entries, **task), NOW, known, self.sdcard / "home")

    def opened(self, state, minutes=0, place="PipePipe", still=False):
        """A place comes to the front; `state` are Tasker's variables and stay. What the sunset would show."""
        state.setdefault("CatchRoot", str(self.root))
        state["PausePlan"] = ""
        result = run("pause.js", self.sdcard, globals=state, locals={"pause_place": place, **({"pause_still": "yes"} if still else {})}, now=self.at(minutes))
        state.update(result["G"])
        self.assertEqual(result["said"], ([["PAI Pause Screen"]] if state["PausePlan"] else []) + ([["PAI Pause Watch"]] if place == "PipePipe" else []))
        return [t["title"] for t in json.loads(state["PausePlan"])["things"]] if state["PausePlan"] else []

    def watched(self, state, visit, minutes):
        """What the watch of the visit that began at `visit` starts at `minutes`."""
        said = run("pause-watch.js", self.sdcard, globals=state, locals={"pause_visit": str(self.at(visit))}, now=self.at(minutes))["said"]
        return said[0][0] if said else ""

    def at(self, minutes):
        return int((NOW + timedelta(minutes=minutes)).timestamp() * 1000)

    def left(self, state, minutes):
        state.update(run("pause-left.js", self.sdcard, globals=state, now=self.at(minutes))["G"])

    def chose(self, state, choice, number="0", minutes=0):
        result = run("pause-choice.js", self.sdcard, globals=state, locals={"pause_choice": choice, "pause_number": number}, now=self.at(minutes))
        state.update(result["G"])
        return result["said"]

    def test_the_pause_comes_up_only_while_something_is_planned(self):
        state = {}
        self.assertEqual(self.opened(state), [])  # no plan arrived yet
        self.told()  # from 12:00 to 13:00; it is 12:15
        self.assertEqual([self.opened({}, m) for m in (-16, 0, 44, 45)], [[], ["Anki"], ["Anki"], []])
        (self.vault / pause.PHONE / "day.json").write_text('{"things": [')
        self.assertEqual(self.opened({}), [])
        self.told(known={"french": kits.Kit(("French",), (kits.Step("link", "https://youtube.com/", "youtube.com"),))})
        self.assertEqual(self.opened({}), [])  # the task opens YouTube itself

    def test_the_pause_comes_up_once_for_each_visit_and_thing(self):
        self.told(("2026-11-28T12:00", "2026-11-28T12:30", False), ("2026-11-28T12:30", "2026-11-28T13:00", False))
        state = {}
        self.assertEqual(self.opened(state), ["Anki"])
        self.left(state, 6)
        self.assertEqual(self.opened(state, 10), [])
        self.left(state, 9)
        self.assertEqual(self.opened(state, 14), ["Anki"])
        self.left(state, 15)
        self.assertEqual(self.opened(state, 16), ["Anki"])  # the next one has begun

    def test_a_planned_time_that_begins_during_a_video(self):
        self.told(("2026-11-28T12:22", "2026-11-28T13:00", False))
        state = {}
        self.assertEqual(self.opened(state), [])
        on = "PAI Pause Watch"
        self.assertEqual((self.watched(state, 0, 1), self.watched(state, 0, 6.9), self.watched(state, 0, 7)), (on, on, "PAI Pause Still"))
        self.assertEqual(self.watched({**state, "SCREEN": "off"}, 0, 7), on)
        self.assertEqual(self.opened(state, 7, still=True), ["Anki"])
        self.assertEqual(self.watched(state, 0, 7.5), "")  # the second look has its own watch
        self.assertEqual((self.watched(state, 7, 16.9), self.watched(state, 7, 17)), (on, "PAI Pause Still"))  # the plan may have changed
        self.assertEqual(self.opened(state, 17, still=True), [])  # the same visit, however long it is
        self.left(state, 18)
        self.assertEqual(self.watched(state, 17, 27), "")

    def test_the_places_are_apart_but_not_today_counts_for_both(self):
        self.told()
        state = {}
        self.assertEqual((self.opened(state, 0, "AsuraScans"), json.loads(state["PausePlan"])["place"]), (["Anki"], "AsuraScans"))
        for minute in range(1, 12):  # a chapter of eleven minutes, with a sign of life each minute
            self.assertEqual(self.opened(state, minute, "AsuraScans"), [])
        self.assertEqual(self.opened(state, 11), ["Anki"])
        self.chose(state, "intentional")
        self.assertEqual((self.opened(state, 20), self.opened(state, 20, "AsuraScans")), ([], ["Anki"]))
        self.chose(state, "off")
        self.assertEqual(self.opened(state, 30, "AsuraScans"), [])
        counts = json.loads((self.vault / pause.PHONE / "pause.json").read_text())["days"]["2026-11-28"]
        self.assertEqual(counts, {"PipePipe on the phone": {"intentional": 1}, "AsuraScans on the phone": {"off": 1}})
        self.told(known={"french": kits.Kit(("French",), (kits.Step("link", "https://asurascans.com/comics", "asurascans.com"),))})
        self.assertEqual((self.opened({}, 0, "AsuraScans"), self.opened({})), ([], ["Anki"]))

    def test_what_he_chose_is_done_and_counted(self):
        self.told()
        state = {}
        self.opened(state)
        self.assertEqual(self.chose(state, "started"), [["mediaControl", "pause"], ["loadApp", "com.ichi2.anki"]])
        self.told(title="Letter", known={})
        self.assertEqual(self.opened(state, 20), ["Letter"])
        locks = [["mediaControl", "pause"], ["goHome", 0], ["systemLock"]]
        self.assertEqual(self.chose(state, "started"), locks)
        self.assertEqual([said[0] for said in self.chose({**state, "NoLock": 1}, "started")][-1], "flash")
        self.assertEqual(self.chose(state, "waited"), [])
        self.assertEqual((self.chose(state, "intentional"), self.opened(state, 40)), ([], []))
        counts = json.loads((self.vault / pause.PHONE / "pause.json").read_text())["days"]
        self.assertEqual(counts, {"2026-11-28": {"PipePipe on the phone": {"started": 2, "intentional": 1, "waited": 1}}})
        self.assertEqual(pause.question(self.sdcard / "home", NOW.date(), self.vault), 4)

    def test_not_today_lasts_until_the_night_is_over(self):
        day = [("2026-11-28T12:00", "2026-11-28T13:00", False), ("2026-11-29T01:00", "2026-11-29T02:00", False), ("2026-11-29T05:00", "2026-11-29T06:00", False)]
        self.told(*day)
        state = {}
        self.opened(state)
        self.chose(state, "off")
        self.assertEqual([self.opened(dict(state), m) for m in (30, 13 * 60, 17 * 60)], [[], [], ["Anki"]])

    def test_a_rehearsal_leaves_nothing_behind(self):
        sample = next(a.findtext("Str[@sr='arg1']") for a in ET.fromstring(build.project()).iter("Action") if a.findtext("Str[@sr='arg0']") == "%PausePlan")
        state = {"CatchRoot": str(self.root), "PausePlan": sample}
        self.assertEqual(self.chose(state, "started")[-1], ["loadApp", "com.ichi2.anki"])
        self.assertEqual(self.chose(state, "started", "1")[-1], ["systemLock"])
        self.chose(state, "off")
        self.assertNotIn("PauseState", state)
        self.assertFalse((self.vault / pause.PHONE).exists())

    # The projects

    def test_the_project_is_current_and_consistent(self):
        committed = build.PROJECT.read_bytes()
        self.assertEqual(committed, build.project(), "run phone-catch/build.py")
        data = ET.fromstring(committed)
        tasks = {t.findtext("id"): t.findtext("nme") for t in data.findall("Task")}
        self.assertEqual({a.findtext("code") for a in data.iter("Action")}, {"547", "129", "479", "30"})
        self.assertEqual(data.findtext("Project/tids"), ",".join(tasks))
        self.assertEqual([(p.findtext("App/pkg0"), *(tasks[p.findtext(m)] for m in ("mid0", "mid1") if p.find(m) is not None)) for p in data.findall("Profile")],
                         [("InfinityLoop1309.NewPipeEnhanced", "PAI Pause", "PAI Pause Left"), (None, "PAI Pause Site")])
        screens = [json.loads(gzip.decompress(base64.b64decode(s.findtext("lj")))) for s in data.findall("Scene")]
        self.assertEqual([s["name"] for s in screens], data.findtext("Project/scenes").split(","))
        shown = {a.findtext("Str[@sr='arg1']") for a in data.iter("Action") if a.findtext("code") == "479"}
        self.assertEqual(shown, {s["name"] for s in screens})
        called = set()

        def walk(node):
            if isinstance(node, dict):
                ids.extend([node["id"]] if "id" in node else [])
                called.update([node["task"]] if node.get("type") == "RunTask" else [])
                if node.get("type") == "WebView":
                    self.assertIsNone(re.search(r"://|%[A-Za-z]|@\{|@@", node["content"]))
                    called.update(re.findall(r"runTask\(\{ name: '([^']+)'", node["content"]))
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        for screen in screens:
            ids = []
            walk(screen)
            self.assertEqual(len(ids), len(set(ids)))
        # Tasker would replace a %name inside a script before running it.
        for script in (a.findtext("Str[@sr='arg0']") for a in data.iter("Action") if a.findtext("code") == "129"):
            self.assertIsNone(re.search(r"%[A-Za-z]", script))
            called.update(re.findall(r"'(PAI [^']+)'", script))
            self.assertIsNone(re.search(r"\bpar\d", re.sub(r"//.*", "", script)), "Tasker does not hand these to a script")
        self.assertLessEqual(called, {*tasks.values()})
        # What a script takes from its task without asking whether it is there is set in that task, or by the page that runs it.
        for task in data.findall("Task"):
            given = {a.findtext("Str[@sr='arg0']")[1:] for a in task.findall("Action") if a.findtext("code") == "547"}
            for a in task.findall("Action"):
                if a.findtext("code") == "129" and task.findtext("nme") != "PAI Pause Choice":
                    needs = set(re.findall(r"String\((pause_\w+)\)", a.findtext("Str[@sr='arg0']")))
                    self.assertLessEqual(needs, given, task.findtext("nme"))

    def test_the_add_on_sees_one_site_and_speaks_to_this_phone_only(self):
        manifest = json.loads((PHONE / "fennec/manifest.json").read_text())
        self.assertEqual(manifest["permissions"], ["http://127.0.0.1/*"])
        self.assertEqual([c["matches"] for c in manifest["content_scripts"]], [["*://*.asurascans.com/*", "*://*.asuracomic.net/*"]])
        port = ET.fromstring(build.project()).find("Profile/Event/Int[@sr='arg1']").get("val")
        self.assertIn(f"'http://127.0.0.1:{port}/pause/asurascans'", (PHONE / "fennec/tell.js").read_text())


if __name__ == "__main__":
    unittest.main()

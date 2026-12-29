#!/usr/bin/env python3
"""The phone takes a new version by itself (ADR 0028): the real scripts of the project against a folder with a release."""
from __future__ import annotations

import json
import re
import shutil
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import phone_catch_smoke
from phone_catch_smoke import PHONE, build, run

sys.modules.setdefault("build", build)
sys.path.append(str(PHONE))
import publish  # noqa: E402

FOLDERS = {"app": {"newFileFolderPath": "Desk", "attachmentFolderPath": "Workshop/Files"}, "daily-notes": {"folder": "Days", "format": "YYYY-MM-DD"}}


def scripts(task: str) -> list[str]:
    found = next(t for t in ET.fromstring(build.project()).findall("Task") if t.findtext("nme") == task)
    return [a.findtext("Str[@sr='arg0']") for a in found.findall("Action") if a.findtext("code") == "129"]


class Update(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = phone_catch_smoke.tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.keys.cleanup)
        folder = phone_catch_smoke.Path(cls.keys.name)
        cls.key, cls.other = publish.key(folder / "one"), publish.key(folder / "two")
        cls.real = PHONE.joinpath("key.pub").read_text().strip()
        cls.update = scripts("PAI Catch")[-1].replace(cls.real, publish.public(cls.key))

    def setUp(self):
        phone_catch_smoke.PhoneCatch.setUp(self)
        self.root.mkdir()
        self.app = self.vault / "Perseverance/Phone/app"
        setup = self.vault / "Workshop/Phone setup/Obsidian"
        setup.mkdir(parents=True)
        (setup / "folders.json").write_text(json.dumps(FOLDERS))
        self.state = {"CatchRoot": str(self.root)}

    def publish(self, version=5, private=None, files=None):
        with mock.patch.object(build, "release", return_value=files) if files else mock.patch.object(build, "HERE", build.HERE):
            return publish.publish(self.vault, private or self.key, version)

    def look(self, now=1796000000000):
        done = run("", self.sdcard, text=self.update, globals=self.state, now=now)
        self.state = done["G"]
        return done["said"]

    def told(self):
        return json.loads((self.vault / "Perseverance/Phone/phone.json").read_text())

    def test_the_mark_fits(self):
        self.assertEqual(build.shell_mark(), build.SHELL_MARK, "Tasker's own part changed: raise SHELL in build.py and set the new mark")

    def test_a_release_is_taken_once_and_told(self):
        self.assertEqual((self.look(), "PaiVersion" in self.state), ([], False))  # nothing published yet
        self.assertTrue(self.publish())
        self.assertFalse(self.publish(6))
        self.look()
        self.assertEqual(self.state["PaiVersion"], "5")
        kept = phone_catch_smoke.Path(self.state["PaiDir"]) / "release"
        self.assertEqual(kept.read_bytes(), (self.app / "release").read_bytes())
        self.assertEqual({k: self.told()[k] for k in ("version", "shell", "page", "problem")}, {"version": 5, "shell": build.SHELL, "page": "143", "problem": ""})
        with mock.patch.object(build, "SHELL", build.SHELL + 1):
            self.publish(7)
        self.assertEqual([len(self.look()), len(self.look()), self.state["PaiVersion"]], [1, 0, "5"])  # asks for the import, once

    def test_only_the_laptop_can_publish(self):
        self.publish()
        whole = (self.app / "release").read_text()
        for bad in (whole.replace("Catch", "Hatch", 1), whole[:-400], "", whole.split("\n", 1)[1]):
            (self.app / "release").write_text(bad)
            self.look()
            self.assertNotIn("PaiVersion", self.state)
            self.assertIn("not signed", self.told()["problem"])
        shutil.rmtree(self.app)
        self.publish(private=self.other)
        self.look()
        self.assertNotIn("PaiVersion", self.state)
        shutil.rmtree(self.app)
        self.publish(9)
        self.look()
        (self.app / "release").write_text(publish.signed(["after.js\t\"\""], 4, self.key))  # an older one of the laptop
        (self.app / "latest").write_text("99")
        self.look()
        self.assertEqual(self.state["PaiVersion"], "9")

    def test_scripts_run_in_their_newest_version(self):
        self.state["CatchRoot"] = str(self.root)
        count = scripts("PAI Catch")[0]
        (self.root / "answers").mkdir()
        (self.root / "answers/1.json").write_text("{}")
        self.assertEqual(run("", self.sdcard, text=count, globals=self.state)["G"]["CatchNew"], "1")
        self.publish()
        self.look()
        self.assertEqual(run("", self.sdcard, text=count, globals=self.state)["G"]["CatchNew"], "1")
        for number, (text, expected) in enumerate((("tk.setGlobal('CatchNew', 'new')", ("new", "")), ("nonsense(", (None, "count.js: SyntaxError"))), 6):
            self.publish(number, files=[f"count.js\t{json.dumps(text)}"])
            self.look()
            after = run("", self.sdcard, text=count, globals={**self.state, "PaiProblem": ""})["G"]
            self.assertEqual((after.get("CatchNew"), after["PaiProblem"][:21]), expected)

    def test_what_is_published_can_be_evaluated(self):
        for line in build.release(FOLDERS):
            name, text = line.split("\t")
            line.encode("ascii")
            if name.endswith(".js") and "/" not in name:
                self.assertIsNone(build.TASKER.search(re.sub(r"tk\.\w+", "", json.loads(text))), name)
            if name in build.PAGES:
                self.assertNotIn("@@", json.loads(text))

    # Obsidian on the phone

    def obsidian(self):
        own = self.vault / ".obsidian"
        (own / "plugins/periodic").mkdir(parents=True)
        for name, value in {"community-plugins": ["calendar"], "appearance": {"theme": "obsidian"}, "app": {"newFileFolderPath": "Zettelkasten", "spellcheck": True},
                            "daily-notes": {"folder": "001Zettelkasten/Daily"}, "workspace": {"a": "001Zettelkasten/x.md"}, "bookmarks": {"items": [{"path": "001Zettelkasten/x/Ann [1].md"}, {"path": "001Zettelkasten/Gone.md"}, {"title": "001Zettelkasten"}]},
                            "plugins/periodic/data": {"daily": {"folder": "001Zettelkasten/Daily", "template": "003functionalFiles/Templates/Day"}, "text": "in 002Files/x, I think\n"}}.items():
            (own / f"{name}.json").write_text(json.dumps(value))
        return lambda name: json.loads((own / f"{name}.json").read_text())

    def test_obsidian_follows_the_laptop_when_the_folders_have_arrived(self):
        read = self.obsidian()
        self.publish()
        said = self.look()
        self.assertEqual(len(said), 1)
        self.assertEqual((read("community-plugins"), read("appearance")), (["calendar", "perseverance-house"], {"theme": "obsidian", "enabledCssSnippets": ["perseverance-signs"]}))
        self.assertEqual((self.vault / ".obsidian/plugins/perseverance-house/main.js").read_text(), (build.HOUSE / "house/main.js").read_text())
        self.assertEqual(read("daily-notes"), {"folder": "001Zettelkasten/Daily"})  # the vault here still has the old folders
        self.assertFalse(self.told()["obsidian"]["arrived"])
        (self.vault / "Days").mkdir()
        (self.vault / "001Zettelkasten/Daily").mkdir(parents=True)  # Syncthing is in the middle of it
        self.look(1796100000000)
        self.assertEqual(read("daily-notes"), {"folder": "001Zettelkasten/Daily"})
        shutil.rmtree(self.vault / "001Zettelkasten")
        (self.vault / "Library/People").mkdir(parents=True)
        (self.vault / "Library/People/Ann [1].md").write_text("")
        self.look(1796200000000)
        self.assertEqual(read("app"), {"newFileFolderPath": "Desk", "spellcheck": True, "attachmentFolderPath": "Workshop/Files"})
        self.assertEqual(read("daily-notes"), FOLDERS["daily-notes"])
        self.assertEqual(read("plugins/periodic/data"), {"daily": {"folder": "Days", "template": "Workshop/Templates/Day"}, "text": "in 002Files/x, I think\n"})
        self.assertEqual(read("bookmarks")["items"], [{"path": "Library/People/Ann [1].md"}, {"path": "001Zettelkasten/Gone.md"}, {"title": "001Zettelkasten"}])
        self.assertEqual(read("workspace"), {"a": "001Zettelkasten/x.md"})
        before = phone_catch_smoke.Path(self.state["PaiDir"]) / "before"
        self.assertEqual(json.loads((before / "daily-notes.json").read_text()), {"folder": "001Zettelkasten/Daily"})
        self.assertEqual((self.look(1796300000000), self.told()["obsidian"]["changed"]), ([], []))

    def test_what_he_changes_on_the_phone_afterwards_stays(self):
        read = self.obsidian()
        (self.vault / "Days").mkdir()
        self.publish()
        self.look()
        own = self.vault / ".obsidian"
        (own / "community-plugins.json").write_text('["other"]')  # an open Obsidian wrote its own again
        self.look(1796100000000)
        self.assertIn("perseverance-house", read("community-plugins"))
        self.assertEqual((phone_catch_smoke.Path(self.state["PaiDir"]) / "before/community-plugins.json").read_text(), '["calendar"]')  # the very first
        self.look(1796200000000)
        (own / "community-plugins.json").write_text('["calendar"]')  # now it is he who switched it off
        (own / "daily-notes.json").write_text('{"folder": "Elsewhere"}')
        for day in range(3, 5):
            self.look(1796000000000 + day * 100000000)
        self.assertEqual((read("community-plugins"), read("daily-notes")), (["calendar"], {"folder": "Elsewhere"}))

    def test_the_report_comes_whatever_happened(self):
        self.obsidian()
        (self.vault / "Days").mkdir()
        hidden = self.vault / ".obsidian/app.json"
        hidden.chmod(0)
        self.publish()
        broken = "tk.flashLong = undefined; tk.writeFile = (p => (...a) => { if (a[0].includes('.obsidian')) throw Error('no'); return p(...a) })(tk.writeFile);\n"
        self.update, whole = broken + self.update, self.update
        self.look()
        self.assertEqual((self.told()["version"], self.told()["problem"]), (5, "obsidian: Error: no"))
        self.update = whole
        self.look(1796100000000)
        self.assertIn("could not read app.json", self.told()["problem"])
        hidden.chmod(0o600)
        self.assertIn("spellcheck", hidden.read_text())

    def test_a_damaged_setting_is_left_alone(self):
        self.obsidian()
        (self.vault / "Days").mkdir()
        for name in ("community-plugins", "app"):
            (self.vault / f".obsidian/{name}.json").write_text('["cal')
        self.publish()
        self.look()
        self.assertEqual([(self.vault / f".obsidian/{n}.json").read_text() for n in ("community-plugins", "app")], ['["cal'] * 2)
        self.assertEqual(self.told()["problem"] + self.state["PaiProblem"], "")


if __name__ == "__main__":
    unittest.main()

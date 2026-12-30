#!/usr/bin/env python3
"""What he says aloud: a scripted recorder, ear and model; what is sent, kept and thrown away."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from datetime import datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from ai_system import aloud, settings
from ai_system.files import Refused, Told

NOW = datetime(2026, 12, 15, 19, 40, tzinfo=ZoneInfo("UTC"))
TEXT = "Dimanche dernier, je suis allée au marché. Je suis mangé dehors parce qu'il faisait beau."
GOOD = {"said": "Je suis mangé dehors", "better": "J’ai mangé dehors", "why": "Manger goes with avoir.", "good": "« parce qu’il faisait beau » sounds natural."}
EXERCISE = {"language": "French", "question": "Racontez votre week-end."}
EMPTY = {part: "" for part in GOOD}


def sound(path: Path, seconds: float, loud: int = 9000) -> None:
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1), file.setsampwidth(2), file.setframerate(16000)
        file.writeframes((loud.to_bytes(2, "little", signed=True) + (-loud).to_bytes(2, "little", signed=True)) * int(seconds * 8000))


class Aloud(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.folder, self.bin = self.tmp / "aloud", self.tmp / "bin"
        self.bin.mkdir()
        self.tool("ear", f'printf "%s\\n" "$*" >>{self.tmp}/heard; echo "{TEXT}"')
        self.sample(20)
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}").start()
        mock.patch.object(settings, "EAR", [str(self.bin / "ear"), "transcribe"]).start()

    def tool(self, name, body):
        path = self.bin / name
        path.write_text(f"#!{os.path.realpath(shutil.which('bash'))}\n{body}\n")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def sample(self, seconds, loud=9000):
        """A recorder that writes this when it is told to stop, as the real one does."""
        sound(self.tmp / "sample.wav", seconds, loud)
        self.tool("pw-record", f'trap \'cp {self.tmp}/sample.wav "${{@: -1}}"; exit\' INT; while :; do sleep .01; done')

    def speak(self, reply=None, typed="yes", exercise=EXERCISE):
        """`typed`: what the panel wrote before it closed the input."""
        told, asked = [], []

        def correct(prompt, check):
            asked.append(prompt)
            if isinstance(reply, Exception):
                raise reply
            return check(GOOD if reply is None else reply)
        read, write = os.pipe()
        with os.fdopen(write, "w") as pipe:
            pipe.write(typed)
        with os.fdopen(read) as stdin, mock.patch("sys.stdin", stdin):
            time.sleep(.05)
            original = subprocess.Popen

            def started(*args, **more):  # the shell needs a moment to set its trap
                found = original(*args, **more)
                time.sleep(.3)
                return found
            with mock.patch.object(aloud.subprocess, "Popen", started):
                answer = aloud.speak(self.folder, exercise, NOW, told.append, correct)
        return answer, [t["stage"] for t in told], asked

    def left(self):
        return sorted(p.name for p in self.folder.iterdir())

    def test_nothing_is_sent_before_he_said_yes(self):
        self.assertIsNone(aloud.may_correct(self.folder))
        for choice in (None, False):
            if choice is not None:
                aloud.allow(self.folder, choice)
            answer, stages, asked = self.speak()
            self.assertEqual((answer["text"], answer["better"], stages, asked), (TEXT, "", ["recording", "hearing"], []))
        aloud.allow(self.folder, True)
        answer, stages, asked = self.speak()
        self.assertEqual({k: answer[k] for k in GOOD}, GOOD)
        self.assertEqual(stages, ["recording", "hearing", "reading"])
        self.assertEqual(asked, [f"The spoken language: French\nThe question: Racontez votre week-end.\n\n## What the program heard\n{TEXT}"])
        self.assertTrue((self.tmp / "heard").read_text().splitlines()[0].endswith("piece.wav --lang fr"))
        self.assertEqual(stat.S_IMODE((self.folder / "choice.json").stat().st_mode), 0o600)

    def test_only_the_first_long_enough_one_of_a_month_is_kept(self):
        self.sample(5)
        self.assertEqual((self.speak()[0]["kept"], self.left()), ("", []))
        self.sample(20)
        self.assertEqual((self.speak()[0]["kept"], self.left()), ("December", ["2026-12-French.wav"]))
        first = (self.folder / "2026-12-French.wav").read_bytes()
        self.sample(30)
        self.assertEqual((self.speak()[0]["kept"], self.left()), ("", ["2026-12-French.wav"]))
        self.assertEqual((self.folder / "2026-12-French.wav").read_bytes(), first)
        self.assertEqual(stat.S_IMODE((self.folder / "2026-12-French.wav").stat().st_mode), 0o600)
        sound(self.folder / "2026-11-French.wav", 1), (self.folder / "notes.wav").write_text("x")
        self.assertEqual([(r["id"], r["label"]) for r in aloud.recordings(self.folder)], [("2026-11-French", "NOV 2026"), ("2026-12-French", "DEC 2026")])
        for bad in ("notes", "../aloud/2026-12-French", "2025-01-French"):
            with self.assertRaisesRegex(Told, "gone"):
                aloud.recording(self.folder, bad)

    def test_what_he_does_not_want_and_what_fails_leaves_nothing(self):
        for typed in ("", "no", "ye"):  # also a panel that broke off
            self.assertEqual(self.speak(typed=typed)[0], {"ok": True, "text": ""})
        self.assertFalse((self.tmp / "heard").exists())
        self.sample(20, loud=30)
        with self.assertRaisesRegex(Told, "heard nothing"):
            self.speak()
        self.tool("pw-record", "exit 1")
        with self.assertRaisesRegex(Told, "microphone gave nothing"):
            self.speak()
        self.sample(20)
        for body in ("exit 3", "true"):
            self.tool("ear", body)
            with self.assertRaisesRegex(Told, "made no text"):
                self.speak()
        (self.bin / "ear").unlink()
        with self.assertRaisesRegex(Told, "did not answer"):
            self.speak()
        with self.assertRaisesRegex(Told, "cannot write down Chinese"):
            self.speak(exercise={**EXERCISE, "language": "Chinese"})
        self.assertEqual(self.left(), [])

    def test_a_long_one_is_heard_in_whole_stretches(self):
        """His dictation cuts 30 seconds and more at every pause, and then takes the scraps for English."""
        rate, path = 16000, self.tmp / "long.wav"
        for seconds in (1, 24, 24.5, 61, 90.3, 300):
            samples = aloud.array.array("h", [9000, -9000] * int(seconds * rate / 2))
            found = aloud.pieces(samples, rate)
            self.assertEqual(sum(found, aloud.array.array("h")), samples)  # nothing is lost or said twice
            self.assertTrue(all(min(len(samples), 10 * rate) <= len(p) < 29 * rate for p in found), seconds)
        samples = aloud.array.array("h", [9000, -9000] * (24 * rate))
        samples[25 * rate:25 * rate + rate // 2] = aloud.array.array("h", [0] * (rate // 2))  # he breathes at 25 s
        first, second = aloud.pieces(samples, rate)
        self.assertTrue(25 * rate <= len(first) <= 25.5 * rate)

        def heard(*says):
            count = self.tmp / "count"
            count.write_text("")
            cases = "".join(f"{n}) {say};; " for n, say in enumerate(says, 1))
            self.tool("ear", f"echo >>{count}; case $(wc -l <{count}) in {cases} esac")
            return aloud.hear(path, "French"), count.read_text().count("\n")
        sound(path, 70)
        self.assertEqual(heard("echo un", "echo deux", "echo trois"), ("un deux trois", 3))
        self.assertEqual(heard("echo un", "exit 1", "echo trois"), ("un … trois", 3))  # he sees that something is missing
        with aloud.wave.open(str(path), "wb") as file:  # he said nothing in the last third
            file.setnchannels(1), file.setsampwidth(2), file.setframerate(rate)
            file.writeframes(aloud.array.array("h", [9000, -9000] * (23 * rate) + [3] * (24 * rate)).tobytes())
        self.assertEqual(heard("echo un", "echo deux"), ("un deux", 2))
        with self.assertRaisesRegex(Told, "made no text"):
            heard("exit 1", "exit 1")

    def test_a_failed_question_keeps_his_text(self):
        aloud.allow(self.folder, True)
        answer, _, _ = self.speak(Told("No connection to ChatGPT."))
        self.assertEqual((answer["ok"], answer["text"], answer["note"]), (True, TEXT, "No connection to ChatGPT."))

    def test_a_correction_quotes_him_and_changes_more_than_spelling(self):
        self.assertEqual(aloud.check(GOOD, TEXT, "French"), GOOD)
        good = {**EMPTY, "good": GOOD["good"]}
        for change in ({"said": "je suis parti"}, {"said": ""}, {"better": ""}, {"why": ""}, {"said": "is mangé dehors"},
                       {"said": "je suis allée au marché", "better": "Je suis allé, au marche"}, {"better": "x" * 200}):
            self.assertEqual(aloud.check({**GOOD, **change}, TEXT, "French"), good, change)
        german = {"said": "ein jede Tag", "better": "ein jeder Tag", "why": "x", "good": ""}
        self.assertEqual(aloud.check(german, "Das ist ein jede Tag.", "German"), german)  # that ending can be heard
        for bad in (None, [], {}, {**GOOD, "said": 3}):
            with self.assertRaises(Refused):
                aloud.check(bad, TEXT, "French")

    def test_a_forgotten_one_ends_by_itself_and_is_not_sent(self):
        aloud.allow(self.folder, True)
        with mock.patch.object(aloud, "record", side_effect=lambda path, began: (sound(path, 5), "over")[1]):
            answer = aloud.speak(self.folder, EXERCISE, NOW, lambda _: None, lambda *_: self.fail("it was sent"))
        self.assertEqual((answer["text"], answer["better"]), (TEXT, ""))
        self.assertIn("did not send", answer["note"])
        read, write = os.pipe()  # nobody closes it
        with os.fdopen(read) as stdin, os.fdopen(write, "w"), mock.patch("sys.stdin", stdin):
            path = self.tmp / "long.wav"
            self.assertEqual(aloud.record(path, lambda: time.sleep(.3), longest=.5), "over")
            self.assertTrue(path.is_file())

    def test_ending_the_program_ends_the_recorder(self):
        code = f"import sys; sys.path.insert(0, {str(Path(aloud.__file__).parents[1])!r}); from pathlib import Path; from ai_system import aloud; " \
            f"aloud.record(Path({str(self.tmp / 'x.wav')!r}), lambda: print('on', flush=True))"
        self.tool("pw-record", f"echo $$ >{self.tmp}/pid; trap exit INT; while :; do sleep .01; done")
        with subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as program:
            self.assertEqual(program.stdout.readline(), b"on\n")
            while not (self.tmp / "pid").is_file() or not (self.tmp / "pid").read_text():
                time.sleep(.01)
            time.sleep(.1)
            program.terminate()
            program.wait(5)
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.tmp / "pid").read_text()), 0)


if __name__ == "__main__":
    unittest.main()

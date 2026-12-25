"""Listen row engine (change 0015): synthetic audio, real FFmpeg, fake pw-play."""
import array
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RATE = 8000
# The table the separate catalogue tool creates.
SCHEMA = """CREATE TABLE clips (
 id INTEGER PRIMARY KEY, source TEXT, member TEXT, stamp TEXT, start REAL, stop REAL,
 text TEXT, tag TEXT, note TEXT DEFAULT '', approved INTEGER DEFAULT 0, vector BLOB,
 UNIQUE(source,member,start,stop,text))"""


def tone(path: Path, *levels: int) -> None:
    """One second of each constant sample value."""
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        for level in levels:
            out.writeframes(array.array("h", [level] * RATE).tobytes())


class Bench:
    def __init__(self, tmp: str):
        self.tmp = Path(tmp)
        self.db_path = self.tmp / "data/brown-player/catalog.sqlite3"
        for name in ("bin", "scratch", "data/brown-player"):
            (self.tmp / name).mkdir(parents=True)
        self.heard = self.tmp / "heard.wav"
        self.pid = self.tmp / "player.pid"
        self.env = dict(os.environ, XDG_DATA_HOME=str(self.tmp / "data"), TMPDIR=str(self.tmp / "scratch"),
                        PATH=f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}", PYTHONPATH=str(ROOT / "python"))
        self.player("")

    def player(self, ending: str) -> None:
        fake = self.tmp / "bin/pw-play"
        fake.write_text(f'#!/bin/sh\ncp "$1" "{self.heard}"\necho $$ > "{self.pid}"\n{ending}\n')
        fake.chmod(0o755)

    def add(self, clip: int, source: Path, note: str, *, member="", start=0, stop=-1, approved=1) -> None:
        stat = source.stat()
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO clips(id,source,member,stamp,start,stop,text,note,approved) VALUES(?,?,?,?,?,?,?,?,?)",
                       (clip, str(source), member, f"{stat.st_size}/{stat.st_mtime_ns}", start, stop, f"line {clip}", note, approved))
        db.close()

    def command(self, *args: str) -> list[str]:
        return [sys.executable, "-m", "ai_system.listen", *args]

    def run(self, *args: str):
        self.heard.unlink(missing_ok=True)
        before = self.db_path.read_bytes() if self.db_path.exists() else None
        done = subprocess.run(self.command(*args), env=self.env, capture_output=True, text=True, timeout=30)
        after = self.db_path.read_bytes() if self.db_path.exists() else None
        assert before == after, "the catalogue is never written"
        assert not list((self.tmp / "scratch").iterdir()), "decoded audio is deleted"
        return done

    def moments(self) -> list[str]:
        done = self.run("moments")
        assert done.returncode == 0 and not self.heard.exists(), done
        return [row["id"] for row in json.loads(done.stdout)]

    def play(self, *args: str) -> int:
        done = self.run("play", *args)
        assert done.returncode == 0 and self.heard.exists(), done
        return json.loads(done.stdout)["id"]

    def silent(self, *args: str) -> None:
        done = self.run("play", *args)
        assert done.returncode != 0 and not self.heard.exists(), done

    def samples(self) -> array.array:
        with wave.open(str(self.heard)) as heard:
            assert heard.getframerate() == RATE
            return array.array("h", heard.readframes(heard.getnframes()))


def test_no_catalogue(b: Bench) -> None:
    assert b.moments() == []
    b.silent("stuck")


def test_selection_and_playback(b: Bench) -> None:
    long, packed = b.tmp / "long  take.wav", b.tmp / "clips.zip"
    tone(long, 100, 200, 300)
    with sqlite3.connect(b.db_path) as db:
        db.execute(SCHEMA)
    db.close()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.write(long, "wavs/A  B-1.wav")
    b.add(3, long, "stuck, unsure", start=1, stop=2)
    b.add(5, packed, "Stuck", member="wavs/A  B-1.wav")
    b.add(7, long, "starting, begin", stop=1)
    b.add(8, long, "done", start=2, stop=3, approved=0)
    b.add(9, long, "just a note", start=0, stop=2)

    assert b.moments() == ["starting", "stuck"], "fixed order; unapproved and unlabelled clips have no key"
    assert b.play("stuck") == 3
    assert b.samples() == array.array("h", [200] * RATE), "exactly the catalogued range"
    assert b.play("stuck", "--after", "3") == 5
    assert len(b.samples()) == 3 * RATE
    assert b.play("stuck", "--after", "5") == 3, "wraps"
    b.silent("done")
    b.silent("no such moment")

    with sqlite3.connect(b.db_path) as db:
        db.execute("UPDATE clips SET approved=0 WHERE id=3")
    db.close()
    assert b.play("stuck", "--after", "5") == 5, "a revoked clip is out at the next press"
    packed.unlink()
    assert b.moments() == ["starting"]
    b.silent("stuck")
    tone(long, 1)
    assert b.moments() == [], "a changed source needs a new review"
    b.silent("starting")


def test_cut_failure_and_stop(b: Bench) -> None:
    source = b.tmp / "long.wav"
    tone(source, *[50] * 25)
    with sqlite3.connect(b.db_path) as db:
        db.execute(SCHEMA)
    db.close()
    b.add(1, source, "done")
    b.play("done")
    assert len(b.samples()) == 20 * RATE

    b.player("exit 1")
    done = b.run("play", "done")
    assert done.returncode == 1 and json.loads(done.stdout) == {"id": 1}, done

    b.player("exec sleep 30")
    b.pid.unlink()
    running = subprocess.Popen(b.command("play", "done"), env=b.env, stdout=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 20
        while not (b.pid.exists() and b.pid.read_text().strip()):
            assert time.monotonic() < deadline, "the player never started"
            time.sleep(0.02)
        running.send_signal(signal.SIGTERM)
        assert running.wait(10) == 128 + signal.SIGTERM
    finally:
        running.kill()
    try:
        os.kill(int(b.pid.read_text()), 0)
    except ProcessLookupError:
        pass
    else:
        raise AssertionError("the player outlived the stop")
    assert not list((b.tmp / "scratch").iterdir())

    b.db_path.write_bytes(b"not a database, but long enough to look like one" * 10)
    assert b.run("moments").returncode == 1


for test in (test_no_catalogue, test_selection_and_playback, test_cut_failure_and_stop):
    with tempfile.TemporaryDirectory() as tmp:
        test(Bench(tmp))
    print(f"PASS {test.__name__}")

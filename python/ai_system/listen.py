"""Play one approved local recording on explicit request (change 0015).

Reads the catalogue made by a separate local tool; never writes it. No model, no network.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

# Moment (the first comma-separated part of a clip's note) and its key in the panel, in display order.
MOMENTS = {
    "starting": "STARTING",
    "coming back": "COMING BACK",
    "too much": "TOO MUCH",
    "stuck": "STUCK",
    "done": "DONE",
}
MAX_SECONDS = 20


def catalogue() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(data) / "brown-player/catalog.sqlite3"


def unchanged(clip) -> bool:
    """The source is still the file that was indexed and reviewed."""
    try:
        stat = os.stat(clip["source"])
    except OSError:
        return False
    return f"{stat.st_size}/{stat.st_mtime_ns}" == clip["stamp"]


def clips() -> dict[str, list]:
    """Approved, playable clips by moment, in ID order."""
    found = {moment: [] for moment in MOMENTS}
    path = catalogue()
    if not path.is_file():
        return found
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id, source, member, stamp, start, stop, note FROM clips"
                          " WHERE approved = 1 ORDER BY id").fetchall()
    finally:
        db.close()
    for row in rows:
        moment = row["note"].split(",")[0].strip().lower()
        if moment in found and unchanged(row):
            found[moment].append(row)
    return found


def play(clip) -> None:
    with tempfile.TemporaryDirectory(prefix="perseverance-listen-") as tmp:
        source = Path(clip["source"])
        if clip["member"]:
            with zipfile.ZipFile(source) as archive, archive.open(clip["member"]) as packed:
                source = Path(tmp, "source.wav")
                with source.open("wb") as out:
                    shutil.copyfileobj(packed, out)
        length = clip["stop"] - clip["start"] if clip["stop"] > 0 else MAX_SECONDS
        decoded = Path(tmp, "clip.wav")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                        "-ss", str(clip["start"]), "-i", str(source), "-map", "0:a:0",
                        "-t", str(min(length, MAX_SECONDS)), "-c:a", "pcm_s16le", str(decoded)],
                       check=True, timeout=30)
        subprocess.run(["pw-play", str(decoded)], check=True, stdin=subprocess.DEVNULL,
                       timeout=MAX_SECONDS + 10)


def main() -> int:
    # Exit through Python, so a stop also ends the player and deletes the decoded audio.
    signal.signal(signal.SIGTERM, lambda number, _: sys.exit(128 + number))
    parser = argparse.ArgumentParser(prog="perseverance-listen", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("moments")
    command = commands.add_parser("play")
    command.add_argument("moment", choices=MOMENTS)
    command.add_argument("--after", type=int, default=0, help="ID of the clip played last")
    args = parser.parse_args()
    try:
        found = clips()
        if args.command == "moments":
            print(json.dumps([{"id": moment, "label": MOMENTS[moment]} for moment, rows in found.items() if rows]))
            return 0
        rows = found[args.moment]
        if not rows:
            raise ValueError("no approved clip for this moment")
        clip = next((row for row in rows if row["id"] > args.after), rows[0])
        # Before playing, so that a clip that fails is passed over on the next press.
        print(json.dumps({"id": clip["id"]}), flush=True)
        play(clip)
        return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        print(f"perseverance-listen: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Reads the tasks of the vault through TaskNotes' own code, in a sandbox that cannot write or reach the network.

`integrations/tasknotes/read.ts` does the reading. Its answer is complete or says that it is not: a task that could not
be read may be the one planned for now.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

from .files import Told, read_json, write_state

MAX_TASKS = 5000  # finished and archived tasks count too
KEPT = "read.json"  # in the state folder of the panel
MAX_KEPT = 32 * 1024 * 1024
INCOMPLETE = "Couldn't read the full plan."
TOO_MANY = f"You have more than {MAX_TASKS} task notes. Move some old ones out of the vault."
UNSUPPORTED = "TaskNotes changed its format. Perseverance needs an update to read it."


def _unavailable(warning: str) -> dict[str, Any]:
    return {"complete": False, "warnings": [warning], "odd": [], "tasks": [], "entries": [], "timeblocks": []}


def _daily_notes(vault: Path, now: datetime) -> list[str]:
    """Yesterday's and today's daily note, as the reader takes them. Obsidian's defaults count when nothing is set."""
    settings = read_json(vault / ".obsidian/daily-notes.json")
    folder = Path(settings.get("folder") or "")
    if (settings.get("format") or "YYYY-MM-DD") != "YYYY-MM-DD" or folder.is_absolute() or ".." in folder.parts:
        raise ValueError("daily notes are set up in a way this cannot follow")
    return [f"{day}={(folder / f'{day}.md').as_posix()}" for day in (now.date() - timedelta(days=1), now.date())]


def _seen(root: Path, *asked: str) -> str:
    """Names every file the reader looks at, by size and moment of writing. What `asked` holds counts as well."""
    found = hashlib.sha256("\n".join(asked).encode())
    files = [root / ".obsidian/daily-notes.json", root / ".obsidian/plugins/tasknotes/data.json"]
    folders = [(root, True)]  # and whether the collection may be described there: at the top, or in a folder like _schemas
    while folders:
        folder, describes = folders.pop()
        with os.scandir(folder) as entries:
            for entry in sorted(entries, key=lambda e: e.name):
                if entry.is_dir(follow_symlinks=False):
                    if not entry.name.startswith(".") or entry.name == ".mdbase":
                        folders.append((Path(entry.path), entry.name.startswith(("_", ".")) if folder == root else describes))
                elif entry.name.endswith(".md") or describes:
                    files.append(Path(entry.path))
    for path in files:
        try:
            info = path.stat(follow_symlinks=False)
            found.update(f"{path}\0{info.st_size}\0{info.st_mtime_ns}\0{info.st_ctime_ns}\n".encode())
        except FileNotFoundError:
            found.update(f"{path}\0\n".encode())
    return found.hexdigest()


def _collect(argv: list[str], seconds: float) -> bytes:
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds, check=True).stdout


def read_snapshot(vault: Path, now: datetime, *, max_tasks: int = MAX_TASKS, seconds: float = 20, state_dir: Path | None = None) -> dict[str, Any]:
    """`now` carries the user's zone. Tasks, their calendar entries around now, and the time blocks of these two days.

    Reading takes most of a second. With `state_dir` the last whole answer is kept there and given again while it is the
    same day and no file has changed; the hour makes no difference to it.
    """
    collector, sandbox, root = shutil.which("perseverance-tasknotes-read"), shutil.which("bwrap"), vault.absolute()
    if not collector or not sandbox:
        return _unavailable("tasknotes_reader_unavailable")
    try:
        if root.resolve(strict=True) != root:  # a link could lead the reader to other files than those that are changed
            return _unavailable("tasknotes_vault_invalid")
        daily = _daily_notes(root, now)
        zone, collector = str(now.tzinfo), str(Path(collector).resolve())
        seen = _seen(root, collector, zone, now.date().isoformat(), str(max_tasks)) if state_dir else ""  # before the reading: what changes meanwhile is read next time
        kept = read_json(state_dir / KEPT, MAX_KEPT) if state_dir else {}
        if kept.get("seen") == seen != "":
            return kept["snapshot"]
        snapshot = json.loads(_collect([
            sandbox, "--die-with-parent", "--new-session", "--unshare-net", "--unshare-pid",
            "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/home", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var",
            "--ro-bind", str(root), "/tmp/collection", "--chdir", "/tmp", "--clearenv",
            "--setenv", "PATH", os.environ.get("PATH", ""), "--setenv", "HOME", "/tmp", "--setenv", "TZ", zone, "--setenv", "LC_ALL", "C.UTF-8",
            collector, "/tmp/collection", now.astimezone(timezone.utc).isoformat(), zone, str(max_tasks), *daily], seconds))
        if state_dir and snapshot.get("complete"):
            write_state(state_dir / KEPT, {"seen": seen, "snapshot": snapshot})
        return snapshot
    except (OSError, ValueError):
        return _unavailable("tasknotes_vault_invalid")
    except subprocess.TimeoutExpired:
        return _unavailable("tasknotes_reader_timeout")
    except subprocess.CalledProcessError:
        return _unavailable("tasknotes_reader_failed")


def named(paths: list[str]) -> str:
    """The notes the user should look at."""
    titles = [f"“{PurePosixPath(path).stem}”" for path in paths]
    return ", ".join(titles[:2]) + (f" and {len(titles) - 2} more" if len(titles) > 2 else "")


def why_incomplete(snapshot: Mapping[str, Any]) -> str:
    if "unsupported_task_type" in snapshot["warnings"]:
        return UNSUPPORTED
    if "task_limit" in snapshot["warnings"]:
        return TOO_MANY
    return INCOMPLETE + (f" Look at {named(snapshot['odd'])} in Obsidian." if snapshot.get("odd") else "")


def read_whole(vault: Path, now: datetime, state_dir: Path) -> dict[str, Any]:
    """For what makes no sense with half of the tasks."""
    snapshot = read_snapshot(vault, now, state_dir=state_dir)
    if not snapshot["complete"]:
        raise Told(why_incomplete(snapshot))
    return snapshot

"""Reads the tasks of the vault through TaskNotes' own code, in a sandbox that cannot write or reach the network.

`integrations/tasknotes/read.ts` does the reading. Its answer is complete or says that it is not: a task that could not
be read may be the one planned for now.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .files import read_json

MAX_TASKS = 5000  # finished and archived tasks count too


def _unavailable(warning: str) -> dict[str, Any]:
    return {"complete": False, "warnings": [warning], "odd": [], "tasks": [], "entries": [], "timeblocks": []}


def _daily_notes(vault: Path, now: datetime) -> list[str]:
    """Yesterday's and today's daily note, as the reader takes them. Obsidian's defaults count when nothing is set."""
    settings = read_json(vault / ".obsidian/daily-notes.json")
    folder = Path(settings.get("folder") or "")
    if (settings.get("format") or "YYYY-MM-DD") != "YYYY-MM-DD" or folder.is_absolute() or ".." in folder.parts:
        raise ValueError("daily notes are set up in a way this cannot follow")
    return [f"{day}={(folder / f'{day}.md').as_posix()}" for day in (now.date() - timedelta(days=1), now.date())]


def _collect(argv: list[str], seconds: float) -> bytes:
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds, check=True).stdout


def read_snapshot(vault: Path, now: datetime, *, max_tasks: int = MAX_TASKS, seconds: float = 20) -> dict[str, Any]:
    """`now` carries the user's zone. Tasks, their calendar entries around now, and the time blocks of these two days."""
    collector, sandbox, root = shutil.which("perseverance-tasknotes-read"), shutil.which("bwrap"), vault.absolute()
    if not collector or not sandbox:
        return _unavailable("tasknotes_reader_unavailable")
    try:
        if root.resolve(strict=True) != root:  # a link could lead the reader to other files than those that are changed
            return _unavailable("tasknotes_vault_invalid")
        daily = _daily_notes(root, now)
        zone, collector = str(now.tzinfo), str(Path(collector).resolve())
        return json.loads(_collect([
            sandbox, "--die-with-parent", "--new-session", "--unshare-net", "--unshare-pid",
            "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/home", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var",
            "--ro-bind", str(root), "/tmp/collection", "--chdir", "/tmp", "--clearenv",
            "--setenv", "PATH", os.environ.get("PATH", ""), "--setenv", "HOME", "/tmp", "--setenv", "TZ", zone, "--setenv", "LC_ALL", "C.UTF-8",
            collector, "/tmp/collection", now.astimezone(timezone.utc).isoformat(), zone, str(max_tasks), *daily], seconds))
    except (OSError, ValueError):
        return _unavailable("tasknotes_vault_invalid")
    except subprocess.TimeoutExpired:
        return _unavailable("tasknotes_reader_timeout")
    except subprocess.CalledProcessError:
        return _unavailable("tasknotes_reader_failed")

"""Files that are written whole or not at all, and the two kinds of refusal every engine knows."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterator

MAX_STATE = 256 * 1024


class Told(Exception):
    """A refusal whose message is shown to the user."""


class Refused(RuntimeError):
    """The model or a note could not do what was asked; `code` is safe to show and to log."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code if not detail else f"{code}: {detail}")
        self.code = code
        self.detail = detail


def revision(path: Path) -> str:
    """What a change that was decided earlier is checked against."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_line(value: Any, limit: int) -> str:
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def replace_file(path: Path, text: str) -> None:
    """An existing file keeps its permissions, a new one is private. The leading dot hides the unfinished file from
    Obsidian and Syncthing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as file:
            with contextlib.suppress(FileNotFoundError):
                os.fchmod(file.fileno(), stat.S_IMODE(path.stat().st_mode))
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def write_json(path: Path, value: dict[str, Any]) -> None:
    replace_file(path, json.dumps(value, ensure_ascii=False))


def write_state(path: Path, value: dict[str, Any]) -> None:
    """The panel's own state: nobody else on this computer may read it."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    write_json(path, value)


@contextlib.contextmanager
def locked(path: Path, *, wait: bool = True) -> Iterator[bool]:
    """Private state that several engines change: read, change and write it under one lock. False: another one has it."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "w") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        yield True


def read_json(path: Path, limit: int = MAX_STATE) -> dict[str, Any]:
    """Empty for anything but a complete, regular file with an object in it: missing, still syncing, a link, damaged."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def change_state(path: Path, change: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Reads private state, changes it and writes it, while no other engine does."""
    with locked(path.with_suffix(".lock")):
        write_state(path, change(read_json(path)))

"""Bounded local TaskNotes reads behind an enforced read-only process boundary.

No task writes, configuration changes, model calls, or raw stderr disclosure.
The companion uses the pinned upstream schema/mapping/calendar implementation.
"""
from __future__ import annotations

import json
import os
import selectors
import shutil
import signal
import stat
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class TaskNotesReadPolicy:
    max_records: int = 5000  # finished and archived tasks count too
    max_output_bytes: int = 8 * 1024 * 1024
    max_error_bytes: int = 32 * 1024
    timeout_seconds: float = 20.0

    def __post_init__(self) -> None:
        for key in ("max_records", "max_output_bytes", "max_error_bytes"):
            value = getattr(self, key)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{key} must be a positive integer")
        if not 0 < self.timeout_seconds <= 120:
            raise ValueError("timeout_seconds must be in (0, 120]")


def _unavailable(warning: str) -> dict[str, Any]:
    return {"source_version": "unavailable", "complete": False, "warnings": [warning],
            "tasks": [], "entries": [], "timeblocks": []}


def _read_metadata(root: Path, relative: str) -> dict[str, Any]:
    path = root
    for part in Path(relative).parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise ValueError("symlink metadata")
    if not stat.S_ISREG(info.st_mode) or info.st_size > 64 * 1024:
        raise ValueError("invalid metadata size/type")
    with path.open("rb") as stream:
        raw = stream.read(64 * 1024 + 1)
    if len(raw) > 64 * 1024:
        raise ValueError("metadata grew beyond bound")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("metadata is not an object")
    return result


def _daily_paths(root: Path, as_of_epoch: int, zone: ZoneInfo) -> list[str]:
    settings = _read_metadata(root, ".obsidian/daily-notes.json")
    # Native ISO daily-note naming is verified for this installation. A different
    # format needs an explicit integration contract, not guessed note matching.
    if settings.get("format", "YYYY-MM-DD") != "YYYY-MM-DD":
        raise ValueError("unsupported daily-note date format")
    folder = settings.get("folder", "")
    if not isinstance(folder, str):
        raise ValueError("invalid daily-note folder")
    relative = Path(folder)
    if relative.is_absolute() or ".." in relative.parts or "\x00" in folder:
        raise ValueError("unsafe daily-note folder")
    day = datetime.fromtimestamp(as_of_epoch, zone).date()
    return [f"{date.isoformat()}={(relative / (date.isoformat() + '.md')).as_posix()}"
            for date in (day - timedelta(days=1), day)]


def _run_bounded(argv: list[str], policy: TaskNotesReadPolicy) -> tuple[bytes | None, str | None]:
    try:
        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None, "tasknotes_reader_start_failed"
    output = bytearray()
    total_error = 0
    failure: str | None = None
    deadline = time.monotonic() + policy.timeout_seconds
    try:
        with selectors.DefaultSelector() as selector:
            assert process.stdout is not None and process.stderr is not None
            selector.register(process.stdout, selectors.EVENT_READ, "out")
            selector.register(process.stderr, selectors.EVENT_READ, "err")
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    failure = "tasknotes_reader_timeout"
                    break
                for key, _ in selector.select(remaining):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    if key.data == "out":
                        output.extend(chunk)
                        if len(output) > policy.max_output_bytes:
                            failure = "tasknotes_reader_output_limit"
                    else:
                        total_error += len(chunk)
                        if total_error > policy.max_error_bytes:
                            failure = "tasknotes_reader_error_limit"
                    if failure:
                        break
                if failure:
                    break
        if failure is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure = "tasknotes_reader_timeout"
            else:
                try:
                    if process.wait(timeout=remaining) != 0:
                        failure = "tasknotes_reader_failed"
                except subprocess.TimeoutExpired:
                    failure = "tasknotes_reader_timeout"
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait()
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()
    return (bytes(output), None) if failure is None else (None, failure)


def read_tasknotes_snapshot(
    vault: str | Path, *, as_of_epoch: int, timezone_name: str,
    policy: TaskNotesReadPolicy = TaskNotesReadPolicy(),
) -> dict[str, Any]:
    """Read a supplied vault; failures return an explicitly incomplete source.

    Neither the collector executable nor arbitrary command verbs are accepted
    from user task/model data. Original stdout/stderr is never logged here.
    """
    if isinstance(as_of_epoch, bool) or not isinstance(as_of_epoch, int) or as_of_epoch <= 0:
        raise ValueError("as_of_epoch must be a positive integer")
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return _unavailable("tasknotes_timezone_invalid")
    root = Path(vault).expanduser()
    try:
        # Reject symlink roots/ancestors rather than quietly changing the source.
        root = root.absolute()
        if root.resolve(strict=True) != root or not root.is_dir():
            return _unavailable("tasknotes_vault_invalid")
        daily_paths = _daily_paths(root, as_of_epoch, zone)
        instant = datetime.fromtimestamp(as_of_epoch, timezone.utc).isoformat()
    except (OSError, ValueError, OverflowError, json.JSONDecodeError, UnicodeError):
        return _unavailable("tasknotes_metadata_unavailable")
    collector = shutil.which("perseverance-tasknotes-read")
    sandbox = shutil.which("bwrap")
    if collector is None or sandbox is None:
        return _unavailable("tasknotes_reader_unavailable")
    collector = str(Path(collector).resolve())
    argv = [sandbox, "--die-with-parent", "--new-session", "--unshare-net", "--unshare-pid",
            "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/home", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var",
            "--ro-bind", str(root), "/tmp/collection", "--chdir", "/tmp", "--clearenv",
            "--setenv", "PATH", os.environ.get("PATH", ""),
            "--setenv", "HOME", "/tmp", "--setenv", "TZ", timezone_name,
            "--setenv", "LC_ALL", "C.UTF-8",
            collector, "/tmp/collection", instant, timezone_name, str(policy.max_records), *daily_paths]
    raw, warning = _run_bounded(argv, policy)
    if warning:
        return _unavailable(warning)
    try:
        snapshot = json.loads(raw)
    except (ValueError, UnicodeError, TypeError):
        return _unavailable("tasknotes_reader_invalid_json")
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("complete"), bool):
        return _unavailable("tasknotes_reader_invalid_envelope")
    return snapshot

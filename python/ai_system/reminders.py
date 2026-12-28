"""Fixed-time planning reminders: deterministic, no model call, nothing written to the vault.

A reminder is shown only when it is still useful: the morning one before noon if today is not
planned yet, the evening one from 18:00 if today is not closed, nobody checked in since then and
tomorrow is not planned yet. A day counts as planned when a planning conversation started, or when
it was kept in the Plan view. Clicking the button runs the given open command.
"""
from __future__ import annotations

import shlex
import subprocess
from datetime import datetime, time, timedelta
from pathlib import Path

from . import settings
from .files import read_json

KINDS = {
    "morning": ("Plan your day", "A few minutes now: what matters today?", "Plan now"),
    "evening": ("Close the day", "How did today go? One tap for each thing.", "Close the day"),
}
ACTION = "open"


def sessions_today(log_dir: Path, now: datetime) -> list[datetime]:
    """Start times of today's planning sessions, from local session-log file names."""
    starts = []
    for path in log_dir.glob(f"{now:%Y-%m-%d}T*.jsonl"):
        try:
            starts.append(datetime.strptime(path.stem, "%Y-%m-%dT%H%M%S").replace(tzinfo=now.tzinfo))
        except ValueError:
            continue
    return starts


def marked_days(base: Path, what: str) -> list[str]:
    """Days that were "kept" (change 0020) or "closed" (change 0021) in the panel. `base`: its private state."""
    days = read_json(base / "day/days.json").get(what)
    return [day for day in days if isinstance(day, str)] if isinstance(days, list) else []


def is_due(kind: str, now: datetime, log_dir: Path) -> bool:
    # The panel's private state sits beside the session logs.
    started, kept = sessions_today(log_dir, now), marked_days(log_dir.parent, "kept")
    if kind == "morning":
        return now.hour < 12 and not started and f"{now:%Y-%m-%d}" not in kept
    if kind == "evening":
        evening = time(*divmod(settings.EVENING, 60))
        return now.time() >= evening and not any(start.time() >= evening for start in started) \
            and f"{now + timedelta(days=1):%Y-%m-%d}" not in kept \
            and f"{now:%Y-%m-%d}" not in marked_days(log_dir.parent, "closed")
    raise ValueError(f"unknown reminder {kind}")


def remind(kind: str, *, now: datetime, log_dir: Path, open_command: str,
           notify: str = "notify-send", timeout_minutes: int = 60) -> str:
    """Show the reminder if due; returns 'skipped', 'opened' or 'dismissed'."""
    if not is_due(kind, now, log_dir):
        return "skipped"
    title, body, button = KINDS[kind]
    argv = [notify, "--app-name=Perseverance", f"--action={ACTION}={button}", "--wait",
            f"--expire-time={timeout_minutes * 60 * 1000}", title, body]
    try:
        chosen = subprocess.run(argv, capture_output=True, text=True, timeout=timeout_minutes * 60 + 30,
                                check=False).stdout.strip()
    except subprocess.TimeoutExpired:
        return "dismissed"
    if chosen != ACTION:
        return "dismissed"
    subprocess.Popen(shlex.split(open_command), start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "opened"

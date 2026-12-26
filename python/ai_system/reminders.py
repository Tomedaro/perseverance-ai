"""Fixed-time planning reminders: deterministic, no model call, nothing written to the vault.

A reminder is shown only when it is still useful: the morning one before noon if today is not
planned yet, the evening one from 18:00 if nobody checked in since then and tomorrow is not
planned yet. A day counts as planned when a planning conversation started, or when it was kept
in the Plan view. Clicking "Plan now" runs the given open command.
"""
from __future__ import annotations

import json
import shlex
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

KINDS = {
    "morning": ("Plan your day", "A few minutes now: what matters today?"),
    "evening": ("Evening check-in", "How did today go? Two minutes to close the day."),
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


def kept_days(log_dir: Path) -> list[str]:
    """Days kept in the Plan view (change 0020), whose private state sits beside the session logs."""
    try:
        kept = json.loads((log_dir.parent / "day/days.json").read_text(encoding="utf-8")).get("kept")
    except (OSError, ValueError, AttributeError):
        return []
    return kept if isinstance(kept, list) else []


def is_due(kind: str, now: datetime, log_dir: Path) -> bool:
    started, kept = sessions_today(log_dir, now), kept_days(log_dir)
    if kind == "morning":
        return now.hour < 12 and not started and f"{now:%Y-%m-%d}" not in kept
    if kind == "evening":
        return now.hour >= 18 and not any(start.hour >= 18 for start in started) \
            and f"{now + timedelta(days=1):%Y-%m-%d}" not in kept
    raise ValueError(f"unknown reminder {kind}")


def remind(kind: str, *, now: datetime, log_dir: Path, open_command: str,
           notify: str = "notify-send", timeout_minutes: int = 60) -> str:
    """Show the reminder if due; returns 'skipped', 'opened' or 'dismissed'."""
    if not is_due(kind, now, log_dir):
        return "skipped"
    title, body = KINDS[kind]
    argv = [notify, "--app-name=Perseverance", f"--action={ACTION}=Plan now", "--wait",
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

"""The two reminders at fixed times: `perseverance-remind morning|evening --open COMMAND`. No model, nothing written.

One is shown only while it is useful: the morning one before noon if today was not kept in the Plan view, the evening one
from the evening on if today is not closed and tomorrow not kept. A click runs the command.
"""
from __future__ import annotations

import argparse
import shlex
import subprocess
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import settings
from .files import read_json

KINDS = {
    "morning": ("Plan your day", "A few minutes now: what matters today?", "Plan now"),
    "evening": ("Close the day", "How did today go? One tap for each thing.", "Close the day"),
}
ACTION = "open"


def marked_days(base: Path, what: str) -> list[str]:
    """Days that were "kept" (change 0020) or "closed" (change 0021) in the panel. `base`: its private state."""
    days = read_json(base / "day/days.json").get(what)
    return [day for day in days if isinstance(day, str)] if isinstance(days, list) else []


def is_due(kind: str, now: datetime, base: Path) -> bool:
    today, tomorrow, kept = f"{now:%Y-%m-%d}", f"{now + timedelta(days=1):%Y-%m-%d}", marked_days(base, "kept")
    if kind == "morning":
        return now.hour < 12 and today not in kept
    return now.time() >= time(*divmod(settings.EVENING, 60)) and tomorrow not in kept and today not in marked_days(base, "closed")


def remind(kind: str, *, now: datetime, base: Path, open_command: str,
           notify: str = "notify-send", timeout_minutes: int = 60) -> str:
    """Show the reminder if due; returns 'skipped', 'opened' or 'dismissed'."""
    if not is_due(kind, now, base):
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


def main() -> int:
    parser = argparse.ArgumentParser(prog="perseverance-remind", description="Show a reminder if it is still due")
    parser.add_argument("kind", choices=sorted(KINDS))
    parser.add_argument("--open", required=True, help="the command a click runs")
    args = parser.parse_args()
    print(remind(args.kind, now=datetime.now(ZoneInfo(settings.local_zone_name())), base=settings.state_dir(), open_command=args.open))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

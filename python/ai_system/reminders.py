"""The reminder at a fixed time: `perseverance-remind morning --open COMMAND`. No model, nothing written.

It is shown only while it is useful: before noon, if nothing was put on today yet. A click runs the command.
"""
from __future__ import annotations

import argparse
import shlex
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import settings
from .files import change_state, read_json

KINDS = {"morning": ("Plan your day", "A few minutes now: what matters today?", "Plan now")}
ACTION = "open"


def _kept(value: dict[str, Any]) -> list[str]:
    days = value.get("kept")
    return [day for day in days if isinstance(day, str)] if isinstance(days, list) else []


def planned_days(base: Path) -> list[str]:
    """Days he put something on. `base`: the private state of the panel."""
    return _kept(read_json(base / "day/days.json"))


def mark_planned(base: Path, day: str) -> None:
    change_state(base / "day/days.json", lambda value: {**value, "kept": [*(d for d in _kept(value) if d != day), day][-400:]})


def is_due(kind: str, now: datetime, base: Path) -> bool:
    return kind == "morning" and now.hour < 12 and f"{now:%Y-%m-%d}" not in planned_days(base)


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

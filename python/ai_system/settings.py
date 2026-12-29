"""What belongs to the user and not to the code: folders, the models, the hours of his day.

`~/NixOS` writes them to a JSON file and names it in PERSEVERANCE_SETTINGS; without it these defaults count.
"""
from __future__ import annotations

import os
from pathlib import Path

from .files import read_json

DEFAULTS = {
    "vault": "~/Sync/Perseverance.Gu",
    # Claude answers only in the conversation about goals, and only while the user has chosen it there.
    "model": "gpt-6.1-terra", "claude_model": "sonnet",
    # The landscape goes from `first` to `last`. An evening begins at `evening` and ends at `night`; from `late` on, TASKS
    # and suggestions are about tomorrow.
    "first": "07:00", "last": "22:45", "evening": "18:00", "late": "21:00", "night": "04:00",
    # What a day should hold at most, besides what repeats. Suggestions stop there; he may put more on it.
    "things": 3,
    # The panel pauses before these sites while something is planned: a name, also found in the site's address, and what
    # its page titles match (a JavaScript pattern, without the browser's own name at the end).
    "pause_sites": {"YouTube": "(^|[-)] )YouTube$", "AsuraScans": "(^|[-|–—] )Asura ?Scans( [-|–—]|$)"},
    # Writes down a sound file on this computer: a command that gets its name and `--lang fr`, and prints the text.
    "ear": ["hyprwhspr", "transcribe"],
    # What a planned task can open on the phone: an application's name, as START or the task has it, and its package.
    "phone_apps": {"Anki": "com.ichi2.anki", "ChatGPT": "com.openai.chatgpt", "Obsidian": "md.obsidian"},
    # Where notes lie in the vault: the Desk, and the Library with a folder for each subject.
    "rooms": {"desk": "Desk", "library": "Library"},
    # What "in the morning" means, in a thought and on the plan cards.
    "parts": {"morning": "09:00", "afternoon": "14:00", "evening": "19:00"},
}
_chosen = {**DEFAULTS, **read_json(Path(os.environ.get("PERSEVERANCE_SETTINGS") or "/nonexistent"))}


def minutes(clock: str) -> int:
    hour, minute = clock.split(":")
    return int(hour) * 60 + int(minute)


VAULT = Path(_chosen["vault"]).expanduser()
MODELS = {"chatgpt": _chosen["model"], "claude": _chosen["claude_model"]}
FIRST, LAST, EVENING, NIGHT, LATE = (minutes(_chosen[key]) for key in ("first", "last", "evening", "night", "late"))
PARTS = _chosen["parts"]
THINGS = _chosen["things"]
PAUSE_SITES = _chosen["pause_sites"]
PHONE_APPS = _chosen["phone_apps"]
ROOMS = _chosen["rooms"]
EAR = _chosen["ear"]
STEP = 15  # minutes by which things are moved in a day
UNKNOWN_LENGTH = 30  # what something without a length takes up when looking for free time
# For the panel, in minutes since midnight, so that it never has hours of its own.
HOURS = {"first": FIRST, "last": LAST, "evening": EVENING, "late": LATE, "night": NIGHT, "step": STEP,
         "unknown": UNKNOWN_LENGTH, "parts": PARTS}


def state_dir(part: str = "") -> Path:
    """Private to this computer. `part`: the folder of one engine."""
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "perseverance-ai" / part


def local_zone_name() -> str:
    tz = os.environ.get("TZ")
    if tz and not tz.startswith(":"):
        return tz
    target = os.path.realpath("/etc/localtime")
    if "zoneinfo/" in target:
        return target.split("zoneinfo/", 1)[1]
    return "UTC"

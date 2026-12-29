"""What the command lines of the engines share: the usual options, the clock, one JSON line, and what he is told when a
command fails. How each reads its input stays with it: for one of them the end of the input means that he has spoken.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from . import settings
from .files import Refused, Told
from .model import problem


def parser(prog: str, description: str) -> argparse.ArgumentParser:
    found = argparse.ArgumentParser(prog=prog, description=description)
    found.add_argument("--vault", type=Path, default=settings.VAULT)
    found.add_argument("--timezone", default=settings.local_zone_name(), help="IANA zone (default: system)")
    return found


def clock(args: argparse.Namespace) -> datetime:
    return datetime.fromtimestamp(time.time(), ZoneInfo(args.timezone))


def emit(answer: dict[str, Any]) -> None:
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")), flush=True)


def answered(prog: str, run: Callable[[], dict[str, Any] | None], broken: str) -> dict[str, Any] | None:
    """What `run` gives, or why there is nothing. `broken`: what he is told when it is nothing he can act on. The text of a
    system error could name a file of his, so only its kind goes to the log, and none of it to him."""
    try:
        return run()
    except Told as error:
        return {"ok": False, "error": str(error)}
    except Refused as error:
        print(f"{prog}: {error.code}", file=sys.stderr)
        return {"ok": False, "error": problem(error.code) or broken}
    except RuntimeError as error:  # from desktop.py, in its own short words
        return {"ok": False, "error": f"Couldn\u2019t do that: {error}."}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"{prog}: {type(error).__name__}", file=sys.stderr)
        return {"ok": False, "error": broken}

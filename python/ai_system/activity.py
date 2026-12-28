"""Whether the computer is in use, for the planner. From ActivityWatch on this computer: no application, page or title."""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any

SERVER = "http://127.0.0.1:5600"
# awatcher closes a stretch of activity only after about three minutes without input, so the newest one may be that old.
FRESH_SECONDS = 300


def activity_state(now: datetime, server: str = SERVER) -> str:
    """"active", "idle" or "unknown". Old or missing data is never read as idle."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # not through a proxy: it is this computer

    def get(path: str) -> Any:
        with opener.open(f"{server}/api/0/{path}", timeout=2) as response:
            return json.load(response)

    try:
        host = get("info")["hostname"]
        [watcher] = [id for id, about in get("buckets").items() if about["type"] == "afkstatus" and about["hostname"] == host]
        [latest] = get(f"buckets/{urllib.parse.quote(watcher, safe='')}/events?limit=1")
        # The server writes nanoseconds, which Python does not read.
        start = datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", latest["timestamp"]))
        if abs(now.timestamp() - start.timestamp() - latest["duration"]) > FRESH_SECONDS:
            return "unknown"
        return {"afk": "idle", "not-afk": "active"}.get(latest["data"]["status"], "unknown")
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown"

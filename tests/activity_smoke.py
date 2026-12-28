#!/usr/bin/env python3
"""Active or idle, from a real HTTP server that answers as ActivityWatch does."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ai_system.activity import activity_state

NOW = datetime(2026, 11, 28, 22, 0, tzinfo=timezone.utc)
HERE, ELSEWHERE = ({"type": "afkstatus", "hostname": host} for host in ("Laptop", "Other"))


def asked(status: str, *, ended: int, buckets: dict | None = None) -> str:
    """What is said when the last stretch, ten minutes long, ended that many seconds ago."""
    start = (NOW - timedelta(seconds=ended + 600)).strftime("%Y-%m-%dT%H:%M:%S.123456789Z")
    pages = {"/api/0/info": {"hostname": "Laptop"}, "/api/0/buckets": buckets or {"afk_Laptop": HERE, "afk_Other": ELSEWHERE},
             "/api/0/buckets/afk_Laptop/events": [{"timestamp": start, "duration": 600, "data": {"status": status}}]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            body = json.dumps(pages.get(self.path.split("?")[0], "wrong page")).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            return activity_state(NOW, f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()


def test_active_idle_and_unknown():
    assert asked("not-afk", ended=100) == "active" and asked("afk", ended=0) == "idle"
    assert asked("afk", ended=400) == "unknown"  # old: not read as idle
    assert asked("odd", ended=0) == "unknown"
    assert asked("afk", ended=0, buckets={"afk_Other": ELSEWHERE}) == asked("afk", ended=0, buckets={"afk_Laptop": HERE, "b": HERE}) == "unknown"
    assert activity_state(NOW, "http://127.0.0.1:1") == "unknown"


if __name__ == "__main__":
    test_active_idle_and_unknown()
    print("PASS")

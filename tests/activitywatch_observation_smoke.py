#!/usr/bin/env python3
"""ActivityWatch observation: pure reduction plus a real loopback HTTP server."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from ai_system.activitywatch_observation import (
    ActivityWatchPolicy,
    project_activitywatch,
    read_activitywatch_snapshot,
)
from ai_system.current_situation import build_current_situation

NOW = int(datetime(2026, 11, 28, 22, 0, tzinfo=timezone.utc).timestamp())
URL = "https://www.example.org/private/path?q=secret"
TITLE = "Secret window title"


def ts(epoch: float) -> str:
    # Nanosecond precision, as aw-server-rust emits.
    return datetime.fromtimestamp(int(epoch), timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + ".123456789Z"


def ev(start: float, duration: float, **data):
    return {"timestamp": ts(start), "duration": duration, "data": data}


def raw(window=None, afk=None, web=None):
    events = {}
    if window is not None:
        events["currentwindow"] = window
    if afk is not None:
        events["afkstatus"] = afk
    if web is not None:
        events["web.tab.current"] = web
    return {"events": events, "warnings": []}


def fresh():
    return raw(
        window=[ev(NOW - 60, 55, app="zen-beta", title=TITLE), ev(NOW - 300, 200, app="kitty", title="x")],
        afk=[ev(NOW - 600, 400, status="not-afk")],  # trails real time, as awatcher does
        web=[ev(NOW - 30, 20, url=URL, title=TITLE, incognito=False, audible=False, tabCount=3)],
    )


def situation(snapshot, warnings=()):
    return build_current_situation(as_of_epoch=NOW, desktop_snapshot=snapshot, source_warnings=warnings)


def test_fresh_events_reduce_to_app_afk_and_domain_without_titles_or_urls():
    snapshot, warnings = project_activitywatch(fresh(), as_of_epoch=NOW)
    assert snapshot["app"] == "zen-beta" and snapshot["afk"] == "not-afk", snapshot
    assert snapshot["domain"] == "example.org"
    assert not snapshot["afk_event_stale"], "AFK lag within tolerance must not read as stale"
    desktop = situation(snapshot, warnings)["observations"]["desktop"]
    assert desktop["availability"] == "fresh" and desktop["activity_state"] == "active", desktop
    assert desktop["source"] == "activitywatch" and desktop["title"] == ""
    text = json.dumps(situation(snapshot, warnings))
    assert TITLE not in text and "private/path" not in text and "secret" not in text


def test_afk_status_produces_idle():
    data = fresh()
    data["events"]["afkstatus"] = [ev(NOW - 100, 90, status="afk")]
    snapshot, _ = project_activitywatch(data, as_of_epoch=NOW)
    assert situation(snapshot)["observations"]["desktop"]["activity_state"] == "idle"


def test_stale_streams_degrade_to_stale_or_unknown_not_idle():
    data = raw(window=[ev(NOW - 900, 100, app="kitty")], afk=[ev(NOW - 900, 100, status="afk")])
    snapshot, _ = project_activitywatch(data, as_of_epoch=NOW)
    assert snapshot["app"] == "" and snapshot["window_event_stale"] and snapshot["afk_event_stale"]
    desktop = situation(snapshot)["observations"]["desktop"]
    assert desktop["availability"] == "stale" and desktop["activity_state"] != "idle", desktop


def test_incognito_and_non_web_urls_yield_no_domain():
    for web in ([ev(NOW - 10, 5, url=URL, incognito=True)], [ev(NOW - 10, 5, url="file:///home/x", incognito=False)]):
        data = fresh()
        data["events"]["web.tab.current"] = web
        assert project_activitywatch(data, as_of_epoch=NOW)[0]["domain"] == ""


def test_future_and_malformed_events_are_ignored_with_warnings():
    data = raw(window=[ev(NOW + 3600, 10, app="future"), {"timestamp": "bad", "duration": 1, "data": {}},
                       {"duration": -1}, ev(NOW - 20, 10, app="kitty")])
    snapshot, warnings = project_activitywatch(data, as_of_epoch=NOW)
    assert snapshot["app"] == "kitty"
    assert "activitywatch_window_event_in_future" in warnings
    assert "activitywatch_window_event_invalid" in warnings


def test_no_server_or_no_events_is_unavailable_not_idle():
    assert project_activitywatch(None, as_of_epoch=NOW) == (None, ["activitywatch_unavailable"])
    snapshot, warnings = project_activitywatch(raw(), as_of_epoch=NOW)
    assert snapshot is None and "activitywatch_no_recent_desktop_events" in warnings
    closed = ActivityWatchPolicy(base_url="http://127.0.0.1:1", timeout_seconds=0.5)
    snapshot, warnings = read_activitywatch_snapshot(as_of_epoch=NOW, policy=closed)
    assert snapshot is None and warnings == ["activitywatch_unavailable"]
    desktop = situation({"source": "activitywatch"})["observations"]["desktop"]
    assert desktop["availability"] == "unavailable" and desktop["activity_state"] == "unknown"


def test_non_loopback_server_is_rejected():
    for url in ("http://192.168.1.2:5600", "https://127.0.0.1:5600", "http://example.org"):
        try:
            ActivityWatchPolicy(base_url=url)
        except ValueError:
            continue
        raise AssertionError(url)


class _Server:
    """Real HTTP server on loopback serving the aw-server REST shape."""

    def __init__(self, buckets, events_by_bucket, oversized=False):
        state = {"queries": []}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                parts = urlsplit(self.path)
                if parts.path == "/api/0/info":
                    body = {"hostname": "Laptop", "version": "v0.13.2 (rust)"}
                elif parts.path == "/api/0/buckets":
                    body = buckets
                elif parts.path.endswith("/events"):
                    bucket = parts.path.split("/")[4]
                    state["queries"].append((bucket, parse_qs(parts.query)))
                    body = events_by_bucket.get(bucket, [])
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                data = json.dumps(body).encode()
                if oversized:
                    data = b" " * (2 * 1024 * 1024) + data
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.state = state
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.policy = ActivityWatchPolicy(base_url=f"http://127.0.0.1:{self.httpd.server_port}")
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def bucket(kind, host="Laptop"):
    return {"type": kind, "hostname": host, "client": "test"}


def test_loopback_fetch_selects_this_host_and_bounds_query():
    buckets = {"win_Laptop": bucket("currentwindow"), "afk_Laptop": bucket("afkstatus"),
               "web_Laptop": bucket("web.tab.current"), "win_Other": bucket("currentwindow", "Other")}
    events = {"win_Laptop": [ev(NOW - 20, 15, app="obsidian", title=TITLE)],
              "afk_Laptop": [ev(NOW - 200, 50, status="not-afk")],
              "web_Laptop": [ev(NOW - 15, 10, url=URL, incognito=False)],
              "win_Other": [ev(NOW - 5, 4, app="other-host-app")]}
    server = _Server(buckets, events)
    try:
        snapshot, warnings = read_activitywatch_snapshot(as_of_epoch=NOW, policy=server.policy)
    finally:
        server.close()
    assert snapshot["app"] == "obsidian" and snapshot["domain"] == "example.org", (snapshot, warnings)
    queried = {b for b, _ in server.state["queries"]}
    assert "win_Other" not in queried
    for _, query in server.state["queries"]:
        assert query["limit"] == [str(server.policy.max_events)] and query["start"] and query["end"]


def test_two_window_watchers_on_one_host_are_ambiguous():
    buckets = {"a": bucket("currentwindow"), "b": bucket("currentwindow"), "afk": bucket("afkstatus")}
    events = {"a": [ev(NOW - 5, 4, app="one")], "b": [ev(NOW - 5, 4, app="two")],
              "afk": [ev(NOW - 100, 50, status="not-afk")]}
    server = _Server(buckets, events)
    try:
        snapshot, warnings = read_activitywatch_snapshot(as_of_epoch=NOW, policy=server.policy)
    finally:
        server.close()
    assert snapshot["app"] == "" and "activitywatch_ambiguous_buckets" in warnings


def test_oversized_response_is_unavailable():
    server = _Server({"a": bucket("currentwindow")}, {}, oversized=True)
    try:
        snapshot, warnings = read_activitywatch_snapshot(as_of_epoch=NOW, policy=server.policy)
    finally:
        server.close()
    assert snapshot is None and warnings == ["activitywatch_unavailable"]


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()

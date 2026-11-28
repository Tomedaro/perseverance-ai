"""Read-only, bounded ActivityWatch observation for Current Situation.

Queries the local aw-server over loopback and reduces recent window, AFK and
browser events to a small desktop snapshot: active application, AFK status and
browser domain. Window titles, URLs and event history are never returned.
A missing or failing server means "unavailable", never "idle".
"""
from __future__ import annotations

import json
import math
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_FRACTION = re.compile(r"\.(\d+)")


@dataclass(frozen=True)
class ActivityWatchPolicy:
    base_url: str = "http://127.0.0.1:5600"
    timeout_seconds: float = 2.0
    max_response_bytes: int = 1024 * 1024
    lookback_seconds: int = 900
    max_events: int = 500
    window_freshness_seconds: int = 120
    # awatcher closes a not-afk span only after its idle timeout (~180 s), so
    # the newest AFK heartbeat legitimately trails real time by that much.
    afk_freshness_seconds: int = 300
    web_freshness_seconds: int = 120
    max_future_skew_seconds: int = 30

    def __post_init__(self) -> None:
        for name in ("max_response_bytes", "lookback_seconds", "max_events",
                     "window_freshness_seconds", "afk_freshness_seconds",
                     "web_freshness_seconds"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(self.max_future_skew_seconds, int) or self.max_future_skew_seconds < 0:
            raise ValueError("max_future_skew_seconds must be a non-negative integer")
        if not 0 < self.timeout_seconds <= 30:
            raise ValueError("timeout_seconds must be in (0, 30]")
        parts = urllib.parse.urlsplit(self.base_url)
        if parts.scheme != "http" or parts.hostname not in _LOOPBACK_HOSTS:
            raise ValueError("base_url must be a loopback http URL")


DEFAULT_POLICY = ActivityWatchPolicy()


def _epoch(timestamp: Any) -> float | None:
    if not isinstance(timestamp, str):
        return None
    # aw-server-rust emits nanoseconds; datetime accepts at most microseconds.
    text = _FRACTION.sub(lambda m: "." + m.group(1)[:6], timestamp.strip(), count=1)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.timestamp()


def _latest(events: Any, *, as_of_epoch: int, policy: ActivityWatchPolicy,
            label: str, warnings: list[str]) -> tuple[float, Mapping[str, Any]] | None:
    if not isinstance(events, list):
        return None
    best: tuple[float, Mapping[str, Any]] | None = None
    for event in events:
        if not isinstance(event, Mapping) or not isinstance(event.get("data"), Mapping):
            warnings.append(f"activitywatch_{label}_event_invalid")
            continue
        start = _epoch(event.get("timestamp"))
        duration = event.get("duration")
        if (start is None or isinstance(duration, bool) or not isinstance(duration, (int, float))
                or not math.isfinite(duration) or duration < 0):
            warnings.append(f"activitywatch_{label}_event_invalid")
            continue
        if start > as_of_epoch + policy.max_future_skew_seconds:
            warnings.append(f"activitywatch_{label}_event_in_future")
            continue
        end = min(start + duration, float(as_of_epoch))
        if best is None or end > best[0]:
            best = (end, event["data"])
    return best


def _domain(data: Mapping[str, Any]) -> str:
    if data.get("incognito") is True or not isinstance(data.get("url"), str):
        return ""
    parts = urllib.parse.urlsplit(data["url"].strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or len(host) > 253:
        return ""
    return host[4:] if host.startswith("www.") else host


def project_activitywatch(raw: Mapping[str, Any] | None, *, as_of_epoch: int,
                          policy: ActivityWatchPolicy = DEFAULT_POLICY
                          ) -> tuple[dict[str, Any] | None, list[str]]:
    """Pure reduction of fetched events to a Current Situation desktop snapshot."""
    if not isinstance(raw, Mapping) or not isinstance(raw.get("events"), Mapping):
        return None, ["activitywatch_unavailable"]
    warnings = [w for w in raw.get("warnings", []) if isinstance(w, str)]
    events = raw["events"]
    window = _latest(events.get("currentwindow"), as_of_epoch=as_of_epoch, policy=policy,
                     label="window", warnings=warnings)
    afk = _latest(events.get("afkstatus"), as_of_epoch=as_of_epoch, policy=policy,
                  label="afk", warnings=warnings)
    web = _latest(events.get("web.tab.current"), as_of_epoch=as_of_epoch, policy=policy,
                  label="web", warnings=warnings)
    if window is None and afk is None:
        return None, sorted(set(warnings + ["activitywatch_no_recent_desktop_events"]))

    window_stale = window is None or as_of_epoch - window[0] > policy.window_freshness_seconds
    afk_stale = afk is None or as_of_epoch - afk[0] > policy.afk_freshness_seconds
    status = str(afk[1].get("status", "")).lower() if afk else ""
    if afk and status not in ("afk", "not-afk"):
        warnings.append("activitywatch_afk_status_unknown")
        status = ""
    app = window[1].get("app") if window and not window_stale else ""
    web_fresh = web is not None and as_of_epoch - web[0] <= policy.web_freshness_seconds
    snapshot = {
        "source": "activitywatch",
        "updated_at": int((window or afk)[0]),
        "app": app[:120] if isinstance(app, str) else "",
        "title": "",
        "afk": status,
        "window_event_stale": window_stale,
        "afk_event_stale": afk_stale,
        "domain": _domain(web[1]) if web_fresh else "",
    }
    return snapshot, sorted(set(warnings))


def _get_json(opener: urllib.request.OpenerDirector, url: str,
              policy: ActivityWatchPolicy) -> Any:
    with opener.open(url, timeout=policy.timeout_seconds) as response:
        body = response.read(policy.max_response_bytes + 1)
    if len(body) > policy.max_response_bytes:
        raise ValueError("response too large")
    return json.loads(body)


def fetch_activitywatch(*, as_of_epoch: int,
                        policy: ActivityWatchPolicy = DEFAULT_POLICY) -> dict[str, Any] | None:
    """Read recent events for this host's buckets; None when the server is unusable."""
    base = policy.base_url.rstrip("/")
    # Never route loopback queries through an environment proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    window_start = datetime.fromtimestamp(as_of_epoch - policy.lookback_seconds, timezone.utc)
    window_end = datetime.fromtimestamp(as_of_epoch + policy.max_future_skew_seconds, timezone.utc)
    try:
        info = _get_json(opener, base + "/api/0/info", policy)
        buckets = _get_json(opener, base + "/api/0/buckets", policy)
        if not isinstance(info, Mapping) or not isinstance(buckets, Mapping):
            return None
        host = info.get("hostname")
        by_type: dict[str, list[str]] = {}
        for bucket_id, meta in buckets.items():
            if isinstance(meta, Mapping) and meta.get("hostname") == host:
                by_type.setdefault(str(meta.get("type", "")), []).append(str(bucket_id))
        warnings: list[str] = []
        events: dict[str, list[Any]] = {}
        query = urllib.parse.urlencode({
            "start": window_start.isoformat().replace("+00:00", "Z"),
            "end": window_end.isoformat().replace("+00:00", "Z"),
            "limit": policy.max_events,
        })
        for kind in ("currentwindow", "afkstatus", "web.tab.current"):
            ids = by_type.get(kind, [])
            # Two window/AFK watchers on one host would contradict each other.
            if len(ids) > 1 and kind != "web.tab.current":
                warnings.append("activitywatch_ambiguous_buckets")
                continue
            collected: list[Any] = []
            for bucket_id in ids:
                path = f"/api/0/buckets/{urllib.parse.quote(bucket_id, safe='')}/events?{query}"
                result = _get_json(opener, base + path, policy)
                if not isinstance(result, list):
                    raise ValueError("events response is not a list")
                collected.extend(result)
            if ids:
                events[kind] = collected
        return {"events": events, "warnings": warnings}
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def read_activitywatch_snapshot(*, as_of_epoch: int,
                                policy: ActivityWatchPolicy = DEFAULT_POLICY
                                ) -> tuple[dict[str, Any] | None, list[str]]:
    return project_activitywatch(fetch_activitywatch(as_of_epoch=as_of_epoch, policy=policy),
                                 as_of_epoch=as_of_epoch, policy=policy)

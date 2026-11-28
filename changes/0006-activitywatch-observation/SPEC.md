# Change 0006 — Phase 2, unit 2: read-only ActivityWatch observation adapter

User approved after the install unit (0005).

## Behavior

- Query the local aw-server over loopback only (http, 127.0.0.1/localhost/::1), with timeouts, response-size and event-count bounds, no proxy, no writes.
- Select this host's `currentwindow`, `afkstatus` and `web.tab.current` buckets; two window or AFK buckets on one host are ambiguous and ignored.
- Reduce recent events to: active app, AFK status, browser domain (from http/https URLs, not incognito). Never return window titles, URLs or event history.
- Freshness per stream: window 120 s, web 120 s, AFK 300 s (awatcher closes a not-afk span ~180 s late). Stale streams degrade to stale/unknown, never to "idle".
- Missing or failing server is "unavailable"; it never silently falls back to the legacy coach file.
- Feed the result into Current Situation as the desktop observation (`source=activitywatch`, plus `domain`). Relation policy is unchanged; app/domain-to-task classification is a later unit.
- Explicit CLI flag `--activitywatch`; summary prints only availability/state booleans.

## Acceptance

Pure and real-loopback-server tests; full isolated gate; one live read-only summary probe. No vault, ActivityWatch, service or config changes.

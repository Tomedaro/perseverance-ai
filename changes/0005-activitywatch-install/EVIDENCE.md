# Change 0005 — ActivityWatch install evidence

## Configuration

`~/NixOS` commits: `b8c752927c` (Home Manager `services.activitywatch`: aw-server-rust 0.13.2 + awatcher 0.4.0, watcher bound to `graphical-session.target` with restart) and `e8b23ba3b6` (removed a Zen policy entry that could not apply: the Zen profile module is deliberately not composed, so extensions are user-managed). System built (`nix build` of the toplevel) before the user's rebuild.

The user's first rebuild failed in Home Manager activation on a pre-existing imperative link `~/.config/systemd/user/graphical-session.target.wants/hyprwhspr.service` (from an earlier hyprwhspr autostart change, unrelated to ActivityWatch). That link was moved to `~/.local/state/hyprwhspr-wants-link.20261128225003`; the second rebuild succeeded.

aw-watcher-web 0.6.0 was installed manually by the user in Zen.

## Observed (metadata only; no event contents read)

- `activitywatch.service` and `activitywatch-watcher-awatcher.service` active/enabled, watcher restarts 0. Server `v0.13.2 (rust)`, listening on `127.0.0.1:5600` only.
- Buckets: `aw-watcher-window_Singularity` (`currentwindow`, data keys `app,title`), `aw-watcher-afk_Singularity` (`afkstatus`, key `status`), `aw-watcher-web-firefox_Singularity` (`web.tab.current`, keys `audible,incognito,tabCount,title,url`).
- At 21:56 UTC (~6 min after start): window 52 events / 291 s covered; AFK 1 event; web 2 events. All three receiving data.
- Watcher logged a handful of transient "window not found / current window unknown" errors around window changes; no crash.
- Pre-existing data from an April 2026 setup is present in the same database (~4,230 window and ~248 AFK events, from 2026-04-29). Kept; the user may choose to remove it.

## Adapter implications

- AFK heartbeat duration lags wall time (168 s covered after ~6 min): freshness must be judged from the newest heartbeat end vs `as_of` with an explicit tolerance, and staleness must yield unknown rather than "away".
- Browser data contains full URLs and titles; the adapter must reduce them to bounded, allowlisted features (e.g. domain) locally and never pass raw history onward.
- Use the loopback query API with timeouts; a missing server is "observation unavailable", not idle.

Acceptance items 1–3 of the spec are met. Next unit: read-only bounded observation adapter.

# Change 0005 — Phase 2, unit 1: install and evaluate ActivityWatch

## Authority

User approved Phase 2 and chose (2026-11-28): nixpkgs packages as Home Manager user services in `~/NixOS`, the user rebuilds; browser watcher now.

## Decision and rationale

- nixpkgs `aw-server-rust` **0.13.2** + `awatcher` **0.4.0** (Hyprland/Wayland window + AFK), via the pinned Home Manager `services.activitywatch` module. Upstream 0.14.3 (multi-device sync, Android merge) is not in nixpkgs; those features are not needed for the first laptop-only slice. Revisit when phone observation is in scope.
- `aw-watcher-web` 0.6.0 (`{ef87d84c-2127-493f-b952-5b4e744245bc}`) force-installed in Zen via existing policy pattern; disabled in private windows.
- Watcher bound to `graphical-session.target` with restart, because it needs the Wayland session environment.

## Privacy boundary

Data stays local: server on 127.0.0.1:5600, storage under `~/.local/share/activitywatch`. Perseverance will read bounded aggregates only (later unit); no raw history leaves the machine or enters model context.

## Scope

`~/NixOS`: new `modules/services/activitywatch/default.nix`, import in `users/daniil/default.nix`, one Zen policy entry. No other host changes. The user's unrelated in-progress files are left untouched.

## Acceptance

1. System configuration builds (no activation by the agent).
2. After the user's rebuild: server responds on loopback; window, AFK and web buckets exist and receive events while the user works; watcher survives restart.
3. Record bucket names/shapes (metadata only, no event contents) as evidence for the adapter unit.

## Next unit (not started)

Read-only bounded observation adapter feeding Current Situation, using ActivityWatch query API, with stale/absent-server handling.

## Rollback

Remove the import and policy entry and rebuild; delete `~/.local/share/activitywatch` if desired.

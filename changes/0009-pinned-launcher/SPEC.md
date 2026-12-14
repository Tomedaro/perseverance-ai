# Change 0009 — Pinned planner launcher

## Why

Super+I (`perseverance-open`) and both reminder timers ran `nix run ~/perseverance-ai` every time they fired. That evaluated the flake and fetched or built its closure on demand. Nothing kept that closure alive across garbage collection. From the user journal for 2026-12-05 to 2026-12-14:

| Reminder result | Runs |
| --- | --- |
| Failed before showing (build failure, or no network for the flake fetch) | 8 |
| Shown and dismissed | 8 |
| Shown and opened (no conversation followed) | 2 |

A working reminder run downloaded about 375 MiB on 2026-12-14. Super+I used the same path, so it probably failed or stalled the same way. That is inferred, not observed. Until the launcher is reliable, usage data mixes launcher failures with product behaviour.

## Behavior

- `~/NixOS` gains a flake input `perseverance-ai` (`git+file:///home/daniil/perseverance-ai`), locked to a commit, with the repository's own pinned nixpkgs. The planner package is part of the Home Manager generation.
- `perseverance-open` runs the packaged `perseverance-plan` in the same floating kitty window. The two reminder services run it directly. No `nix` command runs at launch time.
- `perseverance-plan` is also on the user PATH, for example for `--login-claude`.
- Planner behaviour, reminder timing and the Super+I binding are unchanged.
- Deploying a new planner commit takes `nix flake update perseverance-ai` in `~/NixOS` plus a rebuild. `nix run ~/perseverance-ai` still works for development.

## Non-goals

No planner, reminder-policy, timer or shortcut changes. No GTK window (design unit 9.2). No change to the repository's flake outputs.

## Acceptance

- The NixOS configuration builds. The generated `perseverance-open` and reminder units point at a store path of `perseverance-plan` and contain no `nix run`.
- The `perseverance-plan` path is in the system closure, so garbage collection cannot remove it while the generation is live.
- The packaged reminder entry point runs with networking unshared.
- After activation: a timer run and Super+I both start without evaluating or building anything.

## Rollback

Revert the `~/NixOS` commit and rebuild. Nothing to migrate: session logs and the remembered model stay under `~/.local/state/perseverance-ai/planning`.

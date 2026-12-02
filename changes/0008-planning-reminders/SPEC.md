# Change 0008 — Planning reminders

## Why

Three days after Planning v0 was accepted live (2026-11-29 → 2026-12-02) there were no new planning sessions and no planner-created tasks. Phase 3 (Outcome) needs accepted plans, so the loop has to be started reliably first. Reminders are deterministic and fixed-time, which the foundation allows before the Outcome engine (A8 restricts model-generated interventions, not these).

## Behavior

- `perseverance-plan --remind morning|evening [--open CMD]`: no model call, no vault access.
- Morning (timer 09:00): shown only before 12:00 and only if no planning session started today.
- Evening (timer 19:00): shown only from 18:00 and only if no session started since 18:00 (a morning session does not count).
- "Due" is decided from the local session-log file names; a missed timer (laptop asleep) fires on wake and is skipped if no longer useful.
- The notification has a "Plan now" action and stays up to 60 minutes; clicking runs `perseverance-open`, the same launcher as Super+I. Dismissing does nothing.
- `~/NixOS` module `modules/services/perseverance`: `perseverance-open` (kitty, class `perseverance-plan`, floating rule unchanged), two user services and timers.

## Evidence

- `tests/reminders_smoke.py` (3 tests): morning/evening windows, yesterday's and malformed logs ignored, morning session does not suppress the evening check-in; a click runs the open command with `--action=open=Plan now --wait`; dismiss and skip run nothing; no session files are created. Full isolated gate: exit 0.
- NixOS configuration built (not activated); generated units and the Super+I binding checked. A test notification sent from a transient user service was accepted by the notification daemon (exit 0).
- Not yet observed: a timer firing after the rebuild, and a click opening the planner from the notification.

## Rollback

Remove the module import in `~/NixOS/users/daniil/default.nix` and rebuild; no state to migrate.

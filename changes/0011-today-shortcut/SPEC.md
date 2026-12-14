# Change 0011 — Super+I opens the Today window (design unit 9.2)

Status: approved by the user 2026-12-14; implemented, live check pending — see [evidence](EVIDENCE.md). Authority: [ADR 0011](../../docs/adr/0011-navigation-before-outcome.md). Design: [Engineering §9.2](../../docs/design/2026-12-12/Perseverance-Engineering.md). Depends on [change 0010](../0010-today-view/EVIDENCE.md) (accepted live) and the pinned launcher from [change 0009](../0009-pinned-launcher/SPEC.md).

## Why

Super+I currently opens the terminal planner. On every launch it lists 12 models, then calls the model before the user has typed anything; after 18:00 that call makes it ask an evening review question and propose tasks. The Today window (0010) opens the planned task note or a remembered note locally, with no model, and was accepted on the desktop. This unit makes that window the Super+I surface and keeps the planner one explicit step away. Planner behaviour itself is out of scope (proposed separately as change 0012).

## Behavior

**Super+I** runs `perseverance-launch`, which is `perseverance-today` with `perseverance-open` (the existing kitty planner) as the fallback. The fallback runs only if `perseverance-today` exits non-zero, for example when GTK or the display cannot start.

**Single instance.** `perseverance-today` is the packaged `Gtk.Application` `ai.perseverance.Today`.
- Pressing Super+I while the window is open raises and focuses it. It does not start a second process or re-read the plan.
- A note-section chooser that is open stays as it was.
- A second press never dispatches an open.

**Window placement.** A Hyprland rule makes class `ai.perseverance.Today` float and centre. The window keeps its own size: 768 px wide, height fitted to its content.

**Plan.** A new **Plan** button and `Ctrl+P` are available in every state except while choosing a note.
- They start `perseverance-open` as an argument vector through GLib (no shell), then close the window.
- If the launch fails, the window stays open and shows "Couldn't open the planner." with Retry.

**Unchanged:**
- Reminder notifications: their "Plan now" action still runs `perseverance-open`.
- The planner (`perseverance-plan`), its window rule, the timers and Super+Alt+I.
- Esc still closes the window, and Hyprland returns focus to the previous window.

**Help list.** The keybind help list gains "SUPER I — Perseverance: today's plan (Plan opens the planner)".

## Implementation

- `perseverance-ai`:
  - `today_gtk.py` gets the Plan button and `Ctrl+P` action with the launch-failure state; the command name comes from `--plan-command`, default `perseverance-open`.
  - Update the footer hints to include `Ctrl+P Plan`.
  - No change to `today.py`, the planner or the tests' pure core.
- `~/NixOS`:
  - Run `nix flake update perseverance-ai` to move the pin to the commit with the Plan button. Only the `perseverance-ai` lock node changes; the user's other lock edits stay uncommitted.
  - `hosts/Singularity` passes `perseverance-ai.packages.<system>.today` to the user module.
  - `modules/services/perseverance` installs it and adds `perseverance-launch`.
  - `binds.lua`: Super+I runs `perseverance-launch`.
  - `rules.lua`: add the floating/centred rule.
  - `keybinds-yad.nix`: add the help entry.

## Acceptance

Offline:
1. The isolated gate passes: `nix develop -c bash dev/check.sh`.
2. The NixOS configuration builds.
3. In the generated files:
   - Super+I's bind runs `perseverance-launch`;
   - `perseverance-launch` refers to store paths of `perseverance-today` and `perseverance-open`;
   - the reminder units still run `perseverance-open`.
4. Broadway check, with `obsidian://` and the plan command routed to recording stubs:
   - Plan and `Ctrl+P` launch the plan command once and close the window;
   - a failing plan command shows the retry state;
   - Plan is absent while choosing a note.
5. Fallback: a `perseverance-launch` run with no display falls back to the planner command. Verified with a stub planner.

Live, after `rebuild`, observed by the user:

6. Super+I opens the floating, centred window, which shows the real day's state. Super+I again raises the same window. `hyprctl clients` lists one `ai.perseverance.Today`.
7. Esc closes it and focus returns to the previous window.
8. Plan opens the existing planner window.
9. A reminder's "Plan now" still opens the planner.
10. Record the time from Super+I to the window, and to the plan appearing.

## Non-goals

No planner, prompt, model-picker or reminder-policy change (that is 0012 or a later unit). No new timers, services, daemons, notifications or model calls. No phone work. No change to the Today view's states or pointer.

## Risks

The window uses GTK and Mesa from the repository's pinned nixpkgs, not the system's. The 0010 run on this desktop worked. If a later system update breaks GL, GTK falls back to software rendering; a start failure falls back to the planner.

## Rollback

Revert the `~/NixOS` commit and rebuild. Super+I then runs `perseverance-open` again. No state to migrate; the remembered note stays in `~/.local/state/perseverance-ai/today/`.

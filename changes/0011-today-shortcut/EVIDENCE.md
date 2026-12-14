# Change 0011 — evidence

## Implementation

- `perseverance-ai`:
  - `4fb99c8`: `today_gtk.py` adds a **Plan** button in the footer row and `Ctrl+P`. Both start `--plan-command` (default `perseverance-open`) through `Gio.Subprocess` (argv, no shell), then close the window. If the launch fails, the window shows "Couldn't open the planner." with Retry. Plan is hidden and `Ctrl+P` ignored while choosing a note. Footer hints include `Ctrl+P Plan`.
  - Focus fix found during verification: the footer Plan button existed before the plan was read, so it took initial focus and a bare Enter would have opened the planner. After each render the window now focuses the state's labelled default (the first highlighted button), or the unselected list in Choose/Today, and never Plan.
  - `977a524`: `perseverance-today` exits 1 when no display is available. Before this, GTK errors inside `Gtk.Application` callbacks were printed but the process still exited 0, so the launcher never fell back.
- `~/NixOS` `dd6faba`:
  - `perseverance-ai` re-pinned to `977a524`; only that lock node changed.
  - `hosts/Singularity` and `users/daniil` pass the `today` package.
  - `modules/services/perseverance` adds `perseverance-launch`: `perseverance-today --plan-command <perseverance-open> || exec <perseverance-open>`.
  - `binds.lua`: Super+I runs `perseverance-launch`.
  - `rules.lua`: float and centre `ai.perseverance.Today`.
  - The keybind help gains SUPER I.
  - Reminders, the planner window rule and Super+Alt+I are unchanged.

## Verification, 2026-12-14

1. `nix develop -c bash dev/check.sh`: exit 0, `Standalone offline verification: PASS`. 131 sources compiled; `ALL PASS (Today view)`.
2. The NixOS system build succeeded (`nixos-system-Singularity-27.05.20261201.c555305`); the Alejandra check on the changed Nix files passed.
3. Generated files:
   - `binds.lua` line 101 binds Super+I to `perseverance-launch`.
   - `perseverance-launch` references store paths of `perseverance-today` and `perseverance-open`.
   - Both reminder units still run `perseverance-plan --remind … --open perseverance-open`.
   - `rules.lua` contains the `ai\.perseverance\.Today` float/centre rule.
4. Broadway, on fixture vaults, with recording stubs for the plan command and `obsidian://`:
   - Empty day: focus is on **Open goals**, and Enter recorded the goals URI without starting the plan command.
   - Choose: Enter with no selection did nothing.
   - Plan click and `Ctrl+P` each started the plan command once and closed the window.
   - A non-existent plan command left the window open with "Couldn't open the planner." and Retry.
   - In the section chooser, Plan was hidden, the footer read "Esc Back", and `Ctrl+P` started nothing.
5. Single instance: with the window open, a second `perseverance-today` exited 0 and the process count stayed at 1.
6. Fallback: run with no display (`WAYLAND_DISPLAY`, `DISPLAY` and `BROADWAY_DISPLAY` unset), `perseverance-today` printed "cannot open a display" and exited 1. The launcher form then ran `perseverance-open`, and a stub `kitty` on PATH recorded the planner window command.

## Live, 2026-12-14

The user reported that `rebuild` succeeded and Super+I opens the window and works.

Not reported individually: Super+I again raising the same window, Esc returning focus, Plan opening the planner, a reminder's "Plan now", and timings. The window was observed working, so spec item 6 is accepted as reported; items 7–10 remain open until observed.

## Rollback

Revert `~/NixOS` `dd6faba` and rebuild; Super+I returns to `perseverance-open`.

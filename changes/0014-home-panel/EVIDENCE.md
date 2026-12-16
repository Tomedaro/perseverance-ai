# Change 0014 — evidence

Approved by the user on 2026-12-15, together with [ADR 0013](../../docs/adr/0013-quickshell-home.md). The same day, the user asked for the desktop bar to move to Amber Cathode as well.

## Implementation

- **Collector (`integrations/tasknotes/read.ts`):** tasks also expose:
  - `completed` and `skipped`, from the configured status values;
  - `completedDate` and `dateCreated` as plain dates.

  A malformed or impossible date (`2026-02-30`, `2026-13-01`, `yesterday`) is dropped without failing the read.
- **Engine (`python/ai_system/home.py`):** builds one JSON view from:
  - the pinned reader's snapshot;
  - the change 0010 view selection;
  - the change 0013 kits;
  - `Perseverance/Goals.md`;
  - a private let-go list.

  Actions:
  - `start` prints its result line at once, then makes 12 late-window passes;
  - `retry`, `open`, `open-goals`, `let-go` and `undo-let-go`.

  A row ID that is not in the current view is refused with a message. Start keeps change 0013's 10 s guard across processes, in `last-start.json`.
- **Desktop actions without GTK (`python/ai_system/desktop.py`):**
  - `HyprDesktop` uses Gio for desktop entries and URI handlers, and `hyprctl` for windows;
  - the dictation hint is sent with `notify-send`;
  - `Session.retry` reruns only the named steps.
- **Removed (clean cutover):** the GTK window `today_gtk.py`, the `today` package, the remembered-note pointer and its picker, and `read_today`. `today.py` keeps view selection, note headings, links and kits.
- **Panel (`quickshell/home/shell.qml`):**
  - a resident Quickshell overlay on the focused monitor, toggled over IPC;
  - keyboard focus on demand, never exclusive;
  - the last view shown dimmed with "READING…" until a fresh one arrives;
  - the spec's states, keys, time filter, phosphor recency, milestone track and Let go with Undo.

  Written by a subagent against the contract, then reviewed and fixed here:
  - in the choose state, no Start is highlighted until a row is picked;
  - muted text and control borders use the bar's contrast-checked values;
  - the project-mismatch hint uses muted, not faint;
  - goal rows grow to fit their hints, and long goal names are cut short instead of overlapping.

  The palette table in the spec was updated to match.
- **Contract change during work:** Today rows carry `action` (`start` | `open` | null), so a Today row with a kit can be started, not only the Now row.
- **Packages (`flake.nix`):**
  - `home`: Python with PyGObject; mtn, bubblewrap and libnotify on PATH;
  - `panel`: Quickshell 0.3.2 and VT323 from the pinned nixpkgs, plus the QML, `perseverance-panel` and `perseverance-panel-toggle`.
- **`~/NixOS`:**
  - `perseverance-panel.service` starts with the graphical session;
  - `perseverance-launch` sends the IPC toggle and falls back to `perseverance-open`;
  - the `ai.perseverance.Today` window rule is removed;
  - the Super+I help text is updated.
- **Bar:** the Quickshell bar builds its theme from the new `modules/themes/amber-cathode.nix`; every other consumer of the Instrument theme is unchanged. Recorded in `docs/desktop-shell/DECISIONS.md`.

## Verification, 2026-12-15

1. **`tests/home_smoke.py` (14 tests, real pinned reader):**
   - loose-end selection, order and the cap of 8 with "more";
   - archived and skipped tasks excluded;
   - Let go hides, comes back when the task changes, and Undo works; the file is private, and malformed files are ignored;
   - goals parsing (code fences, subheadings, caps, control characters); missing and oversized notes;
   - recency at every label boundary, from `completedDate` and from completed recurring instances; a future date and a Start never count;
   - project matching ignores case, and a mismatch lists the projects in use;
   - next-step order;
   - all five states;
   - Start emits its line, then 12 passes; a repeated press is refused by the guard; Retry runs only the named step on the current workspace; stale IDs are refused;
   - heading links;
   - the CLI prints exactly one JSON line per command, leaves the vault byte-identical, and starts no model provider.
2. **`tests/tasknotes_reader_smoke.py`:** the completion facts test. `tests/today_smoke.py` was adapted to the removed pointer.
3. **Isolated offline gate (`nix develop -c bash dev/check.sh`):** exit 0. 133 Python sources compiled; the TaskNotes reader, Today and Home suites pass; `Standalone offline verification: PASS`.
4. **Panel check (`dev/panel-check.sh`, headless Sway, fake engine):**
   - every state rendered;
   - one keyboard session drove ↓, ⏎ (start), ⏎ on a Today kit row, `o`, `l`, `u`, `1`–`3`, `0`, `p`, `g` and Esc, and the recorded argv matched exactly;
   - a stale row was refused;
   - the hover buttons on a loose end appeared and stayed identical across captures;
   - no Quickshell warnings.

   It passed three runs in a row, after the check was changed to nudge the pointer until the row reacts: simulated pointer motion arrives late in the headless compositor.
5. **Real-vault render:**
   - the packaged panel ran the packaged engine against the user's vault;
   - the IPC toggle exited 0;
   - "READING…" showed at once, and the fresh view replaced it;
   - the packaged engine's `view` alone, run separately with networking off, took about 1.3 s;
   - the vault was not written.
6. **Fallback:** with no panel instance running, `perseverance-panel-toggle` printed "No running instances" and exited 255, so `perseverance-launch` falls through to the planner.
7. **NixOS (`~/NixOS` `3b391d1` bar palette, `a9434b6` panel wiring and the `perseverance-ai` pin to `cd4cbe0`):**
   - Alejandra formatting passed, and the Singularity system built;
   - the generated `perseverance-panel.service` runs the pinned panel with `PERSEVERANCE_PLAN_CMD` set to `perseverance-open`, conditioned on a Wayland and Hyprland session;
   - `perseverance-launch` toggles the panel and falls back to `perseverance-open`;
   - the `ai.perseverance.Today` rule is gone, and the Super+I bind is unchanged;
   - the bar's generated theme has canvas `#0c0a04` and text `#e07828`;
   - the bar's own checks (12 packaged regressions, plus headless renders of the gallery and bar) passed.

## Live, 2026-12-15

After `rebuild` the user reported that Super+I opens the panel.

**Adjustment requested by the user: "always open in the fifth workspace."** The panel is a layer-shell overlay, so Hyprland places it on a monitor, not a workspace. The adjustment is therefore:
- `perseverance-launch` (`~/NixOS`) switches to workspace 5 (where Obsidian lives), finds its monitor, and calls `perseverance-panel-toggle MONITOR 5`;
- the panel's new IPC `toggleOn(monitor, workspace)` opens on that monitor;
- the panel hides when Hyprland's focused workspace changes away from 5;
- Start and Retry release that tie, because Start switches to a fresh workspace and a failure list must stay visible;
- `toggle` without arguments behaves as before.

Checks:
- the headless panel check passed through `toggleOn HEADLESS-1 5`;
- with no instance running, the toggle with arguments exits 255, so the planner fallback still applies;
- on the live session, the numeric `hl.dsp.focus({ workspace = N })` dispatch was validated as a no-op on the current workspace, and workspace 5 resolves to HDMI-A-1.

After the second `rebuild` the user reported that Super+I switches to workspace 5 and opens the panel there. Not reported individually: the hide on leaving workspace 5, the Amber Cathode bar, Start from the panel, and timings.

**Layout fixes after the user's screenshot ("a bit awkward"):**
- the panel's frame overlapped the bar. The full-screen layer used `ExclusionMode.Ignore`; it now uses `Normal`, so it stays out of the bar's reserved strip;
- a Russian loose-end title ("Вещи на продажу") rendered larger in a fallback font, because VT323 has no Cyrillic. Text outside Latin now uses the mono face at 0.7× size, through `face()` and `px()` at every VT323 site;
- the empty Today column took half the width; it now collapses, and Loose ends spans the panel;
- every goal heading repeated two long instructions and a button. Goals without milestones now get one **+ Add milestones** key, and the projects in use are listed once. A note whose headings are all sections gets a single notice (spec §5 amended).

Checks:
- the headless panel check passed;
- a real-vault render with a stand-in 48 px bar reserving the top strip showed the frame below the strip, the Russian title in proportion, Loose ends at full width, and the goals notice in place of the three rows.

**Bigger panel for easier reading (2026-12-16, user request):**
- the panel service sets `QT_SCALE_FACTOR=1.25` (`~/NixOS`), so Qt renders at that factor on top of the monitor's own scale and text stays sharp;
- at fractional scales the hinted pixel font drew wider than its measured width, clipping "LET GO", so keys got extra padding.

Checks:
- headless renders at 1920×1080 scale 1, and at 2560×1440 scale 1.333 (the HDMI monitor), each with 1.25 on top: every key label whole, panel below the stand-in bar strip;
- a hover probe at 1.25 hovered the row drawn under the pointer;
- the panel check passed again after `dev/panel-check.sh` stopped hard-coding a VT323 store path (it had been garbage-collected) and began building the font from the pinned nixpkgs.
- live, after `rebuild` on 2026-12-16: the user reported the panel bigger and easier to read.

## Finding: the goals note's shape

On the real vault, Goals.md's `##` headings are sections, not goals: "Directions (one theme per evening, rotating)", "Constraints", "Open questions". The panel therefore shows those three as goals, with no tasks matched and no milestones. The spec defines goals as `## Name` headings (§5), so this works as specified, but the goals section only becomes useful once the note has one `## <Goal>` section per goal. Ideally the heading name matches a task project, such as `## French`, with `- [ ]` milestones under it. That edit is the user's; the planner may propose it through the existing goals-note proposal.

## Not yet observed (needs `rebuild`)

- Super+I shows the panel on the focused monitor, with keyboard focus; Esc and a click outside hide it; times recorded.
- With the panel service stopped, Super+I starts the planner.
- Start from the panel opens the French kit.
- The bar in Amber Cathode on the live session.
- After the goals note gets per-goal sections and milestones: matched goals, recency and the track on real data.

## Rollback

Revert the commits in this repository and the `~/NixOS` change, then rebuild. Super+I returns to the GTK window and the bar to Instrument. Delete `~/.local/state/perseverance-ai/home/`.

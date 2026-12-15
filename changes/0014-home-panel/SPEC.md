# Change 0014 — Home panel: Super+I opens a Quickshell home in Amber Cathode

Status: approved by the user 2026-12-15 together with [ADR 0013](../../docs/adr/0013-quickshell-home.md); implemented, live check pending — see [evidence](EVIDENCE.md). Builds on:
- [0010](../0010-today-view/EVIDENCE.md): view selection;
- [0011](../0011-today-shortcut/EVIDENCE.md): Super+I;
- [0013](../0013-start-kits/EVIDENCE.md): Start kits.

Visual reference: the [prototype](../../docs/design/2026-12-15/home-prototype.qml) the user tried on 2026-12-15. They chose the Amber Cathode palette, phosphor recency and milestones.

## Why

The user does not want to open the current window:
- it is usually empty;
- it looks foreign on the desktop;
- it shows no progress.

This unit replaces it with one panel that is never empty: what's next, today, loose ends that fit the time you have, and every goal with how recently it moved and where it is on its own milestone track. It writes nothing to the vault.

## Behavior

### 1. Opening and closing
- **Super+I** toggles the panel on the focused monitor: a centred overlay about 960 px wide.
- **Esc**, Super+I again, or a click outside hides it.
- Keyboard focus is *on demand*, never exclusive, so a stuck panel cannot trap the keyboard.
- The panel is resident (a user service), so it appears at once.
  - On every open it shows the last view, dimmed, with "reading…", and asks the engine for a fresh one. The fresh view replaces it.
  - If the read fails, the panel says "Couldn't read the full plan" and offers **Retry**. It never shows a partial list as complete.
- If the panel service isn't running, Super+I starts the terminal planner instead (the existing fallback).

### 2. Now
The top card uses the existing view selection from change 0010:

| State | Card |
|---|---|
| now | the scheduled task, its project, estimate and kit ("Start opens …"); **Start** if a kit applies, otherwise **Open** |
| choose (overlap) | "Two things are scheduled now"; both listed; Enter does nothing until one is picked |
| today | the next timed item, labelled "NEXT 21:00" |
| empty | "Nothing scheduled today"; then the first loose end that fits, or **Plan** |
| incomplete | the read error with Retry |

- Start is the change 0013 Start: fresh workspace, steps, retry only the failed ones, the late-window passes. Afterwards the panel hides.
- Open opens the task note in Obsidian.

### 3. Today
Today's scheduled tasks and timeblocks, in time order:
- the current one is marked;
- tasks completed today (`completedDate` today) are shown struck through.

At most 8 rows, then "N more in TaskNotes".

### 4. Loose ends
Open, non-archived tasks that are either:
- unscheduled; or
- scheduled before today and still open ("from Mon 14").

Excluded: future-scheduled tasks, recurring templates, completed and skipped tasks.

- **Order:** carried-over first (most recent first), then unscheduled by last modification.
- **Each row:** an estimate chip, the title, the project, and the carried-from date.
- **Time filter** (`1` `2` `3` `0` or the chips): **5m · 15m · 45m · ANY**.
  - Rows that don't fit are dimmed, not hidden.
  - Tasks without an estimate show "?" and fit only ANY.
- **Actions** appear on hover or selection:
  - **Open** (`o`) opens the task note.
  - **Let go** (`l`) hides it from this list only. The hide is stored locally and lifted automatically if the task changes in the vault. **Undo** (`u`) works for the last let-go while the toast is visible.
- At most 8 rows, then "N more".

### 5. Goals
- **Goals** are the `## Name` headings of `Perseverance/Goals.md` (at most 6).
- **Milestones** are the checkbox lines directly under a heading (`- [ ]` / `- [x]`, at most 8).
- A goal matches tasks whose project equals its name, ignoring case.
- **Phosphor recency**, from the latest TaskNotes completion of a matching task (`completedDate`, or a completed recurring instance):

  | Last completion | Label |
  |---|---|
  | today | lit |
  | yesterday | warm |
  | 2–4 days ago | cooling |
  | 5–8 days ago | dim |
  | 9+ days ago | cold |
  | never | "no completions yet" (faint) |

  Start, opening something and ActivityWatch never count.
- **Milestone track:** done squares are filled; the next one pulses and its name is shown. Hovering a square shows its text.
  - A goal without milestones shows a **+ Add milestones** key that opens the goals note at that heading.
- **Next step,** in this order:
  1. the goal's Now or Today task;
  2. its earliest future scheduled task;
  3. its first loose end.

  With none, it shows "no next step" and **Plan**.
- **Mismatch:** a goal no task uses as its project says "no tasks in this project yet"; the projects in use are listed once, under the Goals heading (as change 0013 does for kits).
- **Sections, not goals:** when no heading matches a project and none has milestones, the panel shows one notice instead of the rows: "These headings look like sections, not goals", how to shape the note, the projects in use, and **Open goals** / **Ask the planner**. (Amended 2026-12-15 after live use.)
- **No goals note:** Goals shows "No goals yet" and **Plan**.

### 6. Plan
`p` or **Plan** opens the existing terminal planner (`perseverance-open`) and hides the panel. Planning inside the panel is a later unit.

### 7. Keys
| Key | Action |
|---|---|
| ↑ ↓ | move the selection through Now, Today and Loose ends |
| ⏎ | Start or Open the selected row (Now is selected first) |
| o | open the selected row's note |
| l | let go of the selected loose end |
| u | undo the last let-go |
| 1 2 3 0 | time filter 5m · 15m · 45m · ANY |
| p | plan |
| g | open the goals note |
| Esc | hide |

The hints are printed in the frame's bottom border.

### 8. Look (Amber Cathode)
- **Palette:**

  | Role | Colour |
  |---|---|
  | background | `#0c0a04` |
  | surface | `#110e06` |
  | selected | `#221a08` |
  | border | `#2a2208` |
  | line (decorative) | `#5a4410` |
  | control borders | `#9d7527` |
  | text | `#e07828` |
  | highlight | `#ffb000` |
  | muted | `#b67432` |
  | faint | `#6a4e14` |
  | glow | `#ffc844` |

  Faint is used only for text you can do without; every label you need uses muted or brighter. Muted and control borders are the contrast-checked values the bar uses (2026-12-15, `~/NixOS` `modules/themes/amber-cathode.nix`), so panel and bar match.
- **Type:** VT323 at 20 px and above; JetBrainsMono Nerd Font for small labels.
- **Effects:** soft amber glow on titles, faint scanlines, 2–4 px corners.
- **Frame:** the title, date and key hints sit in the frame's border, as in the prototype.
- **Motion:** only the next-milestone pulse and colour fades, all under 1 s. A `reducedMotion` switch turns them off.

## Implementation scope

- **Collector (`integrations/tasknotes/read.ts`):** also expose `completedDate` and `dateCreated` (dates only). Invalid values are dropped, never failing the read, as with `projects`.
- **Engine (`python/ai_system/home.py`, no GTK):** builds the home view from:
  - the pinned reader's snapshot;
  - the goals note;
  - the change 0013 kits;
  - the let-go file;
  - the clock.

  It reuses `today.py` for view selection, targets and kits. `HyprDesktop` moves out of `today_gtk.py` into `python/ai_system/desktop.py` (Gio only).
- **Command (`perseverance-home`), JSON on stdout:**
  - `view`
  - `start ROW_ID` (stays alive for the late-window passes)
  - `open ROW_ID`
  - `let-go TASK_ID`
  - `undo-let-go TASK_ID`

  Row IDs come from the last view. A stale or unknown ID fails with a message and does nothing.
- **Panel (`quickshell/home/` in this repository):** QML only.
  - It runs `perseverance-home` through Quickshell `Process` (argv, no shell), keeps the last view in memory, and exposes `toggle` over Quickshell IPC.
- **Packaging:**
  - flake packages `home` (engine) and `panel` (Quickshell 0.3.2 and VT323 from the pinned nixpkgs, plus the QML);
  - `today` and `today_gtk.py` are removed.
- **`~/NixOS`:**
  - `perseverance-panel.service` starts with the graphical session;
  - `perseverance-launch` sends the IPC toggle and falls back to `perseverance-open`;
  - the window rule for the old Today class is removed;
  - the input is re-pinned.
- **State:** `~/.local/state/perseverance-ai/home/let-go.json` (mode `0600`). Each entry holds a task ID and the task's `dateModified` when it was let go.

## Acceptance

Offline gate (`dev/check.sh`), plus new `tests/home_smoke.py` on the real pinned reader with fixture vaults:
1. **Loose-ends selection:**
   - unscheduled and carried-over tasks are included;
   - future, recurring, archived, completed and skipped tasks are excluded;
   - order; caps with "N more".
2. **Estimates:** a missing estimate is marked unknown; filtering data is exposed per row.
3. **Let go:**
   - hides the task;
   - the task reappears after it changes in the vault;
   - undo restores it;
   - the file is private, and a malformed file is ignored, not fatal.
4. **Goals parsing:**
   - headings, milestones and caps;
   - malformed, missing or oversized notes;
   - a heading without milestones.
5. **Recency:**
   - from `completedDate` and from completed recurring instances, with the label boundaries above;
   - Start records never count.
6. **Project matching:** ignores case; a mismatch lists the projects in use.
7. **Next-step order,** including "no next step".
8. **View states:** now, choose, today, empty and incomplete map exactly as in §2.
9. **Read-only:** the vault is byte-identical after every command, and no model provider is started.
10. **Collector:** `completedDate` and `dateCreated` are exposed; invalid values are dropped without failing the read.

Panel checks on a headless compositor (Sway, with `grim`, one `wtype` session and `wlrctl`):

11. Every state in §2 renders. The time filter dims non-fitting rows. Hovering a loose end shows steady buttons (the prototype's flicker must not return).
12. A keyboard walk: ↑↓, ⏎, `o`, `l`, `u`, `1`–`0`, `p`, Esc. Every engine call is recorded with exact argv, and a stale row ID is refused.

NixOS:

13. The system builds.
14. The service unit and the IPC launcher are correct, and the old Today window is gone.
15. With the service stopped, Super+I starts the planner.

Live (after `rebuild`):

16. Super+I shows the panel at once, and the fresh view replaces the dimmed one. Both times are recorded.
17. On the real vault:
    - the goals match the user's Goals.md;
    - recency matches real completions;
    - after the user adds milestones, the track shows them.
18. Start from the panel opens the French kit as in change 0013.

## Non-goals (later units under ADR 0013)

- Done, move to today, capture, and marking a milestone reached (all vault writes).
- Planning inside the panel; the bar item and timer.
- Moving the desktop bar to Amber Cathode (a separate `~/NixOS` decision).
- Model calls, notifications, ActivityWatch use, and the remembered-note picker.

## Rollback

Revert the commits in this repository and the `~/NixOS` change, then rebuild: Super+I returns to the GTK window. Delete `~/.local/state/perseverance-ai/home/`.

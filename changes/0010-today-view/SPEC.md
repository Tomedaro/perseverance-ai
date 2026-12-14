# Change 0010 — Read-only Today view (design unit 9.1)

Status: approved by the user 2026-12-14; implemented, see [evidence](EVIDENCE.md). Authority: [ADR 0011](../../docs/adr/0011-navigation-before-outcome.md). Design: [Engineering §9.1](../../docs/design/2026-12-12/Perseverance-Engineering.md), [UX §4](../../docs/design/2026-12-12/Perseverance-UX-UI.md).

## Why

Planning v0 has had no sessions since 2026-11-29. The first design hypothesis is that reaching the material for a goal or a planned task costs too much. This unit tests that with the smallest local surface: one window that says what is planned and opens the place to do it. It uses no model and changes no data.

## Observable result

A development command `nix run .#today` (package `perseverance-today`) opens one GTK 4 window for the configured vault (default `~/Sync/Perseverance.Gu`, same as the planner). The window appears before the plan is read. It shows "Reading today's plan…" and then exactly one of these states:

| State | When | Content and keys |
| --- | --- | --- |
| Incomplete | Planning snapshot missing, partial or invalid | "I couldn't read the full plan." Retry, Open vault, Close. Nothing from the partial read is shown. |
| Now | Resolver returns one current timed commitment | Title, local time range, **Open task note** (Enter). |
| Choose | Resolver returns `ambiguous` | Distinct rows with times and no preselection. Up/Down or 1–9 select; Enter does nothing until a row is selected, then opens it. |
| Today | Nothing current, but all-day scheduled or later timed occurrences exist for the local day | "For today": up to 8 rows labelled with times or "Today", then "+N more". Selecting a row and pressing Enter opens its task note. |
| Empty | No scheduled occurrence today | "Nothing scheduled." **Open goals** (`Perseverance/Goals.md`) and **Choose a note**. |

In every state except Incomplete, a valid remembered note appears as one secondary row, labelled with its name, its section and "Remembered <date>". If it is invalid, the window shows a repair row instead (below). Esc closes. Every action has a visible button; the keys only add shortcuts.

**Choose a note**
1. A file dialog starts in the vault. The pick must be a regular `.md` file whose resolved path stays inside the vault.
2. The window lists that note's headings, plus "Whole note".
3. The user chooses one, then **Open** (once) or **Remember and open**.
4. Only Remember writes the pointer. **Forget** on the secondary row deletes it.

**Broken pointer**
- Note missing: "The saved note moved." Choose again, Forget.
- Heading missing: "The saved section moved." Open note, Choose again, Forget.

**Opening** builds `obsidian://open?vault=<vault folder name>&file=<percent-encoded vault-relative path>[%23<heading>]` from typed parts. It dispatches the URI through `Gio.AppInfo.launch_default_for_uri`; no shell is involved. A dispatch is reported only as "Open requested", never as started work. If the dispatch fails, the window stays open with "Couldn't open Obsidian." and Retry.

## Design

- **`python/ai_system/today.py`** holds the pure core. It must not import GTK.
  - `read_today(vault, as_of_epoch, timezone_name, state_dir)` reads one snapshot with the existing `read_tasknotes_snapshot`. It reuses `build_tasknotes_situation(…, snapshot=…)` with no ActivityWatch and no `ai_dir` for the current-intent decision, and derives the day's all-day and later timed occurrences from that same snapshot.
  - Task → note-path mapping comes from the snapshot's `tasks[].path`. It stays inside this module and is never added to the planning context or Current Situation.
  - `choose_view(...)` returns the state, its rows and the enabled actions as plain data, recomputable from the same inputs. The order follows design §9 "Entry decision", reduced to the states above.
  - Helpers: heading extraction (ATX headings outside frontmatter and fenced code, note at most 1 MiB, at most 200 headings), pointer validation, and URI construction.
- **Pointer store**
  - Location: `$XDG_STATE_HOME/perseverance-ai/today/pointer.json`, directory `0700`, file `0600`, written by atomic replace.
  - Content: `{version: 1, kind: "obsidian_open", relative_note, anchor_kind: "heading"|null, anchor, label, saved_at}`.
  - Validation on load: relative POSIX path; no `..`, absolute or control characters; `.md`; resolved inside the vault with no symlink escape; size bound. Any failure returns a broken pointer, never an exception.
- **`python/ai_system/today_gtk.py`** is the thin `Gtk.Application` shell (application id `ai.perseverance.Today`).
  - The snapshot read runs on a worker thread. Its result goes back through `GLib.idle_add`, tagged with a request generation so a stale result cannot replace a newer one.
  - URI dispatch is the only side effect apart from the pointer file.
- **`flake.nix`** adds package `today`: Python with `pygobject3`, plus `gtk4` and its typelibs on the wrapper's `GI_TYPELIB_PATH`, plus the pinned reader. The dev shell is unchanged, because the gate tests only the pure core. Nothing is wired into `~/NixOS`.
- **`tests/today_smoke.py`** joins the broad smoke list. It builds fixture vaults from `integrations/tasknotes/fixtures/vault`, runs the real pinned collector, and reuses the existing vault-digest approach.

## Acceptance

Offline, in the isolated gate (`nix develop -c bash dev/check.sh`):

1. The fixture has a goals note and no tasks: Empty state with Open goals, which produces the goals-note URI. Choose a heading in a practice note fixture (with accents and punctuation) and Remember it. A fresh `read_today` then shows that pointer as the secondary row, and opening it produces the exact heading URI.
2. A timed task covering `as_of`: Now state; the action targets that task's note path.
3. Two overlapping timed tasks: Choose state with no preselected row. Opening without a selection dispatches nothing.
4. An all-day task scheduled today and nothing current: Today state, row labelled "Today". A due-only or unscheduled task is not listed.
5. An incomplete or invalid snapshot: Incomplete state; nothing launchable from the partial data.
6. Broken pointers: missing note, missing heading, traversal, absolute path, symlink escape and malformed JSON each yield the specified repair choices without raising. Forget removes the file.
7. The vault digest is unchanged across read, choose, open (stubbed dispatcher), remember and forget. Pointer writes touch only the state directory.
8. No model provider starts: stub `codex` and `claude` executables on PATH record any invocation, and none is recorded. `today.py` does not import the planning model or provider code.

Live, on the laptop (recorded in `EVIDENCE.md`, contents of private notes excluded):

9. `nix run .#today` with networking off and no provider login: the window appears, the live vault reaches a valid state, and Enter on an opened item brings Obsidian to the note (and the heading, if Obsidian honours it). If the heading jump is not honoured, the label becomes "Open note" and the limitation is recorded.
10. Record one-time setup time for remembering a note, plus cold (first run in the session) and warm timings: window visible, and plan ready.
11. The vault is byte-identical after the session, as checked by the digest.

## Non-goals

No planning, proposal or task creation; no capture; no task-state change; no edits to Goals.md. No notifications, timers, ActivityWatch use or observation inference. No new planner schema or model context fields. No Find/search, Stuck, return points, workspace control, multi-file opening or external (non-Obsidian) targets. No Super+I or NixOS change (that is unit 9.2). No telemetry or new logs.

## Rollback

Remove the `today` package, the two modules and the smoke entry. Delete `$XDG_STATE_HOME/perseverance-ai/today/`. The planner, vault and NixOS configuration are unaffected.

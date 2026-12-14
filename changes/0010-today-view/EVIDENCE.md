# Change 0010 — evidence

## Implementation

- `python/ai_system/today.py` is the pure core: `read_today`, `choose_view`, the pointer store (`load_pointer`, `save_pointer`, `forget_pointer`), `note_headings`, `relative_from_picked`, `target_uri`/`vault_uri`, and `Session` (selection and Enter).
  - It reads one snapshot through `read_tasknotes_snapshot` and reuses `build_tasknotes_situation(…, snapshot=…)` for the current-intent decision. Later timed rows reuse `normalize_tasknotes` on the same snapshot.
  - Task note paths come from the snapshot's `tasks[].path`; an unlinked timeblock opens its daily note. Neither is added to Current Situation or the planning context.
- `python/ai_system/today_gtk.py` is the `Gtk.Application` shell (`ai.perseverance.Today`).
  - The plan is read on a worker thread and delivered through `GLib.idle_add`, tagged with a request generation.
  - The note picker is `Gtk.FileDialog` rooted at the vault, followed by a section list.
  - A successful URI dispatch closes the window.
  - On an empty day, a valid remembered note is the focused default, so Enter opens it.
  - Styling uses the design palette (#20212C surface, peach #FFCAAB primary, lavender #C4B8FF times).
- `flake.nix` adds package `today` (`perseverance-today`): pinned Python with `pygobject3`, GTK 4.22.4 via `wrapGAppsHook4`, and the pinned reader and bubblewrap on PATH. Nothing changed in `~/NixOS`.
- `tests/today_smoke.py` (8 tests) is added to `dev/run-smoke.sh`.

### Spec mismatches

- `today.py` imports `GOALS_NOTE` from `planning.py`, and the shell imports `local_zone_name` and `DEFAULT_VAULT`, rather than duplicating them. This imports the module that defines the provider classes, but nothing constructs or calls a provider. Acceptance 8 is checked at runtime with recording `codex`/`claude` stubs.
- The Obsidian `file` parameter omits the `.md` extension (link-path form), so a heading can be appended as `%23<heading>`.
- Headings containing Obsidian link syntax (`#`, `|`, `^`, `[`, `]`) are not offered as anchors.

## Offline verification

`nix develop -c bash dev/check.sh`: exit 0 in 65 s, `Standalone offline verification: PASS`. It compiled 131 Python sources and ran all broad smoke scripts, including `today_smoke.py` (`ALL PASS (Today view)`), plus the full task-initiation, public and generated gates and the documentation/patch checks.

The tests use the real pinned collector on fixture vaults, covering spec acceptance 1–8:

1. Empty day with goals: the goals URI is exact. Headings skip frontmatter and fenced code and exclude link syntax. A heading with accents and punctuation (`Café – l’accueil ?`) is remembered (directory `0700`, file `0600`), reappears on the next read, and opens as the exact percent-encoded URI. The vault name contains a space.
2. One current timed task: Now state targets `Tasks/<name>.md`. Two reads give an equal view, and Enter dispatches the task-note URI.
3. Two overlapping tasks: Choose state with no preselection. Enter, and an out-of-range selection, dispatch nothing; selecting row 2 opens it.
4. Date-level task today plus a later timed task: Today state with "Today" and "15:00–15:30" rows. An ended task, tomorrow's date-level task, a due-only task and an unscheduled task are not listed. Nothing is preselected.
5. A malformed task note and a missing vault: Incomplete state, no rows, nothing dispatched.
6. Pointers:
   - Valid, missing note and missing heading are distinguished.
   - Traversal, absolute, `./`, control characters, an anchor with `#`, a wrong version, an inconsistent anchor kind, a bad date, malformed JSON and an oversized file are each `invalid`.
   - A symlink escaping the vault is `note_missing`.
   - The picker rejects outside files, symlink escapes, non-Markdown files and missing files.
   - Forget removes the file and is idempotent.
7. The vault digest is unchanged across read, headings, activate, remember, open and forget; the state directory is left empty.
8. Recording `codex`/`claude` stubs first on PATH: never invoked.

## GTK verification (Broadway, fixture vaults)

The built package ran under `gtk4-broadwayd` (`GDK_BACKEND=broadway`, `GDK_DEBUG=no-portals`) and was driven from a headless browser. A temporary `mimeapps.list` routed `x-scheme-handler/obsidian` to a stub that records URIs, so no real desktop or Obsidian was touched.

- Now, Choose, Today, Empty and Incomplete states rendered as specified, each with its footer hints.
- Choose: Enter with no selection recorded nothing and the window stayed open. Pressing `2` highlighted row 2; Enter then recorded `obsidian://open?vault=Choose&file=Tasks%2FTailor%20the%20support%20CV` and the window closed.
- Choose a note: the in-process file chooser opened at the vault root. Typing the note path showed the section list (Whole note, three headings). Choosing "Offering help" and pressing **Remember and open** recorded `…file=French%2FCare%20conversations%23Offering%20help` and wrote `pointer.json` (`0600`).
- Reopened: "Remembered 2026-12-14" with **Open Care conversations · Offering help** focused. Enter recorded the same URI.
- A pointer saved in another vault showed "The saved note moved." with Choose again and Forget.
- Esc closed the window.

## Live read (real vault, contents not exported)

Run with networking unshared (`unshare -rn`), timezone from the system, and a temporary state directory:

| Run | `read_today` | Result |
| --- | --- | --- |
| First in session | 0.85 s | `empty`, goals note found, warning `unrelated_malformed_notes_skipped` |
| Warm | 0.87 s | same |
| Warm | 0.87 s | same |

The vault digest was identical before and after. Starting the packaged interpreter and importing GTK took 0.22–0.24 s (`perseverance-today --help`). The window is shown before the read starts, so the plan appears about 1.1 s after launch.

## Live desktop acceptance, 2026-12-14

Reported by the user after running `nix run path:/home/daniil/perseverance-ai#today` on Hyprland with the real vault:

- The window opened.
- Choosing a note section and **Remember and open** brought Obsidian to the note.
- A heading choice opened that exact heading, so Obsidian honours the `%23heading` suffix and no "Open note" fallback label is needed.
- One-time setup (choosing and remembering a note) took about 10 seconds.

Spec item 9 passed for the heading jump. Whether this run had networking off was not reported; the offline read was verified separately above. Item 10 setup cost is recorded; cold/warm read timings are in the live-read section. Window-visible time on Hyprland was not measured separately. Item 11: the vault is unchanged by reading, as the live digest above shows, and the remembered pointer is written only to local state.

## Rollback

Remove package `today`, `today.py`, `today_gtk.py`, `tests/today_smoke.py` and its smoke entry. Delete `~/.local/state/perseverance-ai/today/`.

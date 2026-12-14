# Change 0013 — evidence

Approved by the user 2026-12-14 with ADR 0012, decision **A1** (move already-open kit apps to the task workspace).

## Implementation

`perseverance-ai`: `f16ccba` and `d10fd98`. `~/NixOS`: `bb5cc8e`, which re-pins only the `perseverance-ai` lock node.

- **`integrations/tasknotes/read.ts`**
  - Each task record may carry `projects`: strings only, `[[target|alias]]` reduced to the alias or file stem, 1–120 characters, no control characters, at most 10.
  - Non-string values are dropped instead of failing the read, because projects never affect scheduling.
- **`today.py`**
  - **Desktop entries.** `installed_apps()` is a pure-Python index of visible desktop entries (XDG data dirs, first match wins; NoDisplay/Hidden entries shadow later duplicates). Nothing is executed.
  - **Resolution.** `resolve_kit()` accepts only:
    - an app name the user typed that matches exactly one entry;
    - an https URL that appears verbatim in a user message, with an optional `via` app resolved the same way;
    - a vault note the user named that resolves to exactly one file, with an optional heading present in it;
    - the `dictation` hint.

    Unknown kinds, extra fields and more than 5 steps are rejected.
  - **Store.** `kits.json`: directory `0700`, file `0600`, versioned, at most 64 KiB and 20 kits. A kit with any invalid stored step is dropped whole. `save_kit` replaces by project, case-insensitively.
  - **Rows.** Rows whose task project has a kit carry `kit`.
  - **`Session.start`**
    1. Enters an empty workspace.
    2. Runs the steps in order, with hints last.
    3. Returns the failed steps, so only those can be retried.
    4. Ignores a repeated press within 10 s.
    5. Records no outcome.
- **`planning.py`**
  - `start_kit` (null or `{project, steps}`) is a required, nullable schema field. The instructions say to propose a kit only when asked and only from the user's words.
  - The context gains "Projects that already have a Start kit" (names only).
- **`planning_cli.py`**
  - The kit is resolved against the user's own messages and shown in full: note path and heading, app name and desktop ID, full URL and the app that opens it, hint text.
  - The planner then says which open tasks it would reach, or lists the project names in use.
  - The kit is saved only on `y`; the decision is fed back to the conversation like task decisions.
- **`today_gtk.py`**
  - `HyprDesktop` calls `hyprctl` as an argument vector. It enters the empty workspace with `hl.dsp.focus({ workspace = "empty" })`, reads `activeworkspace -j`, and moves each matching window with `hl.dsp.window.move({ workspace = "<id>", follow = false, window = "address:<addr>" })`. That form was verified on Hyprland 0.57.0 with a throwaway window, not one of the user's.
  - Matching uses each app's `StartupWMClass`, falling back to the desktop-ID stem.
  - Apps start through `Gio.DesktopAppInfo` and URIs open through `launch_uris`; the hint uses `Gio.Notification`.
  - **Now state:** "Opens: …" and **Start** (Enter), plus **Open task note**.
  - **Lists:** a "Start" marker on rows with a kit, "Enter starts: …" for the selected row, and an **Open task note** button.
  - **Failure state:** lists the failed steps with Retry for those only.

### Spec mismatches and additions

- **Links without `via` (default browser):** their window is **not** moved. Moving the main browser window would carry every open tab to the task workspace. Links with `via` (for example ChatGPT) and app steps follow A1.
- **Project-name reach line:** added because the live vault's French task uses project `French` (planner-written). A kit proposed for "French speaking" would match nothing, and the planner now says so before saving.
- **Hint delivery:** the hint is a desktop notification sent by the Today application. It was not observed in the isolated test bus (see below).

## Verification, 2026-12-14

Isolated gate `nix develop -c bash dev/check.sh`: exit 0, `Standalone offline verification: PASS`, 131 sources compiled. Planning: `ALL PASS (21 tests)`. Today view, reader and intent suites: all pass.

1. **Kit resolution** (`test_kit_resolution_accepts_only_what_the_user_typed`):
   - Accepted: the full French kit (note › heading, Anki, ChatGPT-project link via ChatGPT, LearnHarness, dictation), resolved to exact steps.
   - Rejected, one problem each (9): an ambiguous app name, an `http` URL, an untyped URL, an untyped `via` app, an ambiguous note, an untyped path, an unknown hint, an extra `command` field, and an unknown kind.
   - Six steps are cut to five, with a message. A wikilink project, an extra top-level key and a non-object are rejected.
   - `test_installed_apps_lists_visible_entries_first_match_wins` covers the desktop index.
2. **Planner** (`test_start_kit_is_shown_resolved_and_saved_only_on_yes`, `test_kit_for_an_unused_project_name_says_which_projects_exist`):
   - The kit is shown with app IDs, the full URL and its handler, plus the reach line. The untyped "Telegram" step is shown as ignored.
   - `n` leaves no `kits.json`; `y` writes it with mode `0600`.
   - Context: no kit means no project list. After saving, "French speaking" is listed with no URL or desktop ID.
   - A mismatched project name lists the projects in use.
3. **Reader** (`test_task_projects_are_exposed_as_bounded_names_and_never_reach_intent`): `["French speaking", "Langs", "Thesis"]`, with the non-string and over-long values dropped. The read stays complete, and Current Situation does not contain the names.
4. **Today**
   - `test_rows_of_a_project_with_a_kit_offer_start_and_others_do_not`: only the kit's project row has a kit, and Enter with no selection does nothing.
   - `test_start_switches_workspace_then_runs_steps_and_retries_only_failures`, with a fake desktop:
     - the exact call order is enter → bring and open the Obsidian heading URI → bring and launch Anki → bring ChatGPT and open the project URL in it → bring LearnHarness (failing) → notify;
     - a repeat press after 5 s is ignored;
     - Retry runs only LearnHarness;
     - when the workspace switch fails, steps still run, nothing is moved, and the result is reported;
     - the vault is unchanged.
5. **GTK under Broadway**, with stub `hyprctl` on PATH, stub desktop entries in `XDG_DATA_HOME`, a private D-Bus session, and Obsidian/ChatGPT/Anki stubs that record calls:
   - The Now screen showed "Opens: Care conversations › Offering help · Anki · ChatGPT · LearnHarness" and **Start** focused.
   - Enter produced, in order:
     1. the empty-workspace dispatch and `activeworkspace`;
     2. the Obsidian URI with the heading;
     3. one move of the stub Anki window from workspace 3 to the new workspace 42 (the stub Zen window was left alone);
     4. Anki, then the ChatGPT stub with the project URL;
     5. LearnHarness.
   - The window then closed.
   - With a kit step pointing at a missing desktop entry, the window stayed open: "STARTED, WITH PROBLEMS — Couldn't open LearnHarness" with Retry. That run found a real bug: PyGObject raises `TypeError` when `DesktopAppInfo.new` finds nothing. It now becomes a step failure.
6. The NixOS system build with the new pin succeeded. The packaged planner started offline (`unshare -rn`) and quit with the usual header.

### Incident during verification

The first missing-app check left the system data dirs visible, so Gio found the real `learnharness.desktop`, and the test launched the user's real LearnHarness on workspace 4. It was closed within about a minute through `hl.dsp.window.close` and its processes ended. No data was touched. Later runs restricted `XDG_DATA_DIRS` to the stub directory.

## Not yet observed (needs `rebuild`)

Spec items 6–8:
- ask the planner for the French kit; use the project name **French**, which the existing task uses;
- Super+I → Start:
  - a fresh workspace with the note at its heading, Anki, the ChatGPT languages project inside the desktop app (still unverified) and LearnHarness;
  - already-open Obsidian and ChatGPT moved there;
  - the dictation hint notification;
- record setup time and Start-to-ready time, and whether the kit pulled toward writing or chatting instead of speaking.

## Rollback

Revert `d10fd98` and `f16ccba`, and `~/NixOS` `bb5cc8e`, then rebuild. Delete `~/.local/state/perseverance-ai/today/kits.json`.

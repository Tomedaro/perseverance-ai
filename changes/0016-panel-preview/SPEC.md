# Change 0016 — Preview the home panel from the checkout

Status: approved by the user 2026-12-25; see [evidence](EVIDENCE.md).

## Why

Trying a panel change meant committing it, pushing it, updating the pin in `~/NixOS` and rebuilding. The user should be able to see and hear a change before any of that.

## Behavior

`bash dev/preview.sh`, run in a terminal:
- opens the panel from this checkout, at the installed panel's size, with the user's real plan and clips;
- reloads and shows itself again when a QML file is saved; a QML error is printed and the last working version stays;
- runs the checkout's Python, so a saved engine change applies at the next action;
- shows or hides on Enter, and ends on Ctrl+C or when the terminal closes.

The installed panel is not stopped, replaced or reconfigured, and Super+I still opens it. This replaces the first idea of pausing it: with nothing paused, there is nothing to restore if the preview crashes.

Actions are real: Start opens apps, and Let go is stored in the same private file.

A restart of the preview is needed after changes to `flake.nix` or the TaskNotes reader.

## Implementation scope

- `dev/preview.sh`.
- `flake.nix`: `preview-env`, the panel's tools with engines that read Python from the checkout. The deployed packages must not change.
- `DEVELOPMENT.md`: when and how to use it.

## Acceptance

1. The `home`, `listen` and `panel` derivations are identical before and after.
2. On a headless compositor, from a copy of the checkout:
   - it opens;
   - a saved QML edit and a saved Python edit both appear;
   - a QML error is printed and the panel stays;
   - Enter hides and shows it;
   - Ctrl+C leaves no process behind.
3. The offline gate passes.
4. Live, observed by the user: it opens beside the installed panel, and Super+I still opens the installed one.

## Rollback

Revert the commit. Nothing is installed.

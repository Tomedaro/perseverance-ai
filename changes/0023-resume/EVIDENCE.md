# Change 0023 — evidence

## Offline, 2026-12-27

- **Engine:** `tests/home_smoke.py` starts a task without a kit (a fresh workspace, nothing opened) and one that no list shows; goes back to its workspace, but not to one of an earlier Hyprland session; keeps one line per task and offers the latest; undoes one step; turns a start left overnight into a place; keeps "finished" for that evening only; and reads damaged files. `tests/day_smoke.py` closes a day with places, restores them with undo, and checks that no line reaches the Plan view's data, a model prompt or a note.
- **Panel:** `dev/panel-check.sh` walks through start, stop by its own shortcut, undo, back, continue, closing the day with a new line, and the next morning, with the real engine and a desktop that records its calls. The notes stay unchanged until the day is closed, and undo restores them.

## Live, 2026-12-27

The user tried it in the preview on his own desktop: "It works, feels right!" He asked for the install.

## Not yet observed

- The installed panel.
- A place continued on another day.
- Super+N, which needs a key binding in `~/NixOS`.

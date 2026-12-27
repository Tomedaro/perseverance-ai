# Change 0026 - A board to choose and draw on, and checks that cannot pretend

Status: asked for by the user on 2026-12-27 ("choose between variants/renders, implementations, ideas... with ability to draw over them", "tests that are just pretending to be useful"). Development tools only, except one narrower `except` in `home.retry`. See [evidence](EVIDENCE.md).

## Board

`dev/board.py FOLDER` serves a page on this computer only. It shows variants that work, choices and ideas. The user tries a variant, freezes it at any moment, draws and writes on it, and presses Send. The answer and each drawing, as a page with the marks on it, land in `FOLDER/answers/`.

Existing annotation tools were not used: they draw on a dead screenshot, or need a browser extension, and none lets the user compare variants or answer questions in the same place.

## Checks

1. The panel check runs the panel as installed, with Catch, Listen and the day engine present.
2. Each state shows its message; Enter does not choose between two tasks; a failed application is tried again.
3. `desktop.py` has a test, and the stand-in desktops can only do what the real one can.
4. `dev/quick.sh` finds tests that start a program instead of importing it, checks the panel when it changed, and names changed files that nothing checks.

Not in this change: removing old code, splitting `shell.qml`, fewer documents and the faults found in the review. They are questions on the first board.

## Rollback

Revert the commit. Nothing installed depends on it.

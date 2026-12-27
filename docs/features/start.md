# Start, stop and come back

## START

- Goes to a fresh workspace, or the one chosen for the project or task, and opens what is remembered there: applications, pages and notes, up to five.
- **It learns by asking once,** after a stop, which of the applications open on that workspace to open next time. The line under a task, or OPENS…, changes it. Only the window class, workspace and address are read, never a title. [ADR 0012](../adr/0012-start-kits.md), [ADR 0018](../adr/0018-coach-card.md)
- An application with one window is moved to the task; with several, a new window is opened there. If none appears in about five seconds, the latest one is moved after all. A page goes to the browser's latest window, so the task's own window has to exist first.
- No shell commands and no arguments: only installed applications, https pages and vault notes.

## Coming back

- STOP HERE keeps one line in the user's words, for each task. A new line replaces the old one. Home shows the last place first, with CONTINUE, unless something is planned for now.
- FINISHED only prepares the evening close. Marking a task done stays there.
- **The lines are private:** not in the vault, not on the phone, in no prompt. [ADR 0017](../adr/0017-return-points.md)

## The Coach card

- In the corner of the task's workspace after START; it shrinks after nine seconds and never takes the keyboard by itself.
- **I'M STUCK sends ChatGPT** the task's name, what the user says is in the way, and steps already offered. Nothing else.

## On trial until 10 January 2027

It has failed if places are saved but not continued, if he still opens the same applications by hand after START, or if he closes the card because it is in the way.

Hyprland cannot run inside the panel check, so window moves are tested against a stand-in `hyprctl`. After changing them, try the real one: `~/NixOS/modules/desktop/hyprland/tests/centered-layout.nix` shows how to start his version in a virtual machine.

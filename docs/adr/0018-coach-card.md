# ADR 0018 — START learns what a task needs, and a card stays with it

## Status

Accepted, 2026-12-27, by the user, with [change 0024](../../changes/0024-coach-card/SPEC.md).

## Context

[ADR 0012](0012-start-kits.md) lets START open what the user approved for a project, but a kit could only be made in a conversation with the terminal planner, and the user has none. [ADR 0017](0017-return-points.md) made START work without a kit, so it opens nothing. In his product decisions of 2026-12-26 the user asked that relevant material be opened and prepared for him, and on 2026-12-27 that a small Coach window accompany a task.

He allowed the panel to look at the names of the open applications when he stops, and approved the screens.

## Decision

- **One look, at one moment.** When the user stops or finishes a started task, and nothing is remembered for it, the panel reads which applications have a window on that task's workspace. Only the window class, workspace and address that Hyprland reports are used; titles are discarded unread. Nothing is stored until the user says yes.
- **What is remembered is a Start kit** in the private file of ADR 0012, for a project or for one task. "Open nothing" is an answer too, and ends the question.
- **A fresh workspace is the default, not a rule.** The user may give a project or a task a workspace of his own; START then goes there and leaves what is open.
- **One window is moved, several stay.** An application that is open elsewhere with one window comes to the task. With several, they stay and a new one is opened. This replaces decision A1 of change 0013, which moved every window. Obsidian and applications that declare a single main window are still moved whole.
- **The card never takes the keyboard uninvited.** It takes it only to ask where the user stopped, what to open next time, or what is in the way. It is visible only where the task's workspace is, unless he calls it.
- **"I'm stuck" is a requested answer** under [ADR 0014](0014-requested-answers.md): one call per press, through the user's ChatGPT subscription, within the day's limit. It holds the task's name, his words and the steps already offered. It never holds his private line or the applications. "I'm tired" calls no model.
- **A step he accepts becomes the task's line.** He can change it when he stops.

## Consequences

- A window that no installed application claims, such as a terminal with a class of its own, is not offered.
- An application's name does not say which document or page was open. A page has to be added by its address.
- The five-minute card is the only thing that appears by itself, and only after the user pressed FIVE MORE MINUTES.

# ADR 0017 — A task can be left with one private line

## Status

Accepted, 2026-12-27, by the user, with [change 0023](../../changes/0023-resume/SPEC.md).

## Context

[ADR 0012](0012-start-kits.md) kept return points behind the Outcome gate. The foundation calls them a resume capsule ([architecture, section 10](../foundation/02_TARGET_ARCHITECTURE.md)), meant to make coming back cheaper, and asks for a deterministic first version. The user's product decisions of 2026-12-26 ask for the same scene, and he approved its screens the next day.

Start existed only for tasks whose project had a Start kit. The user has none, so every task could only be opened as a note in Obsidian, which most of his tasks do not need.

## Decision

- **Return points come before the Outcome engine**, without any model.
- **The panel remembers which task was started, and for each task one line in the user's words.** A new line replaces the old one; there is no history. Nothing is inferred: a start is what was pressed, not evidence of work.
- **The lines are private.** They stay in the local state folder. They are not written to the vault, not synchronised, and not part of any prompt.
- **START works for every task.** It goes to a fresh workspace and opens what the project's kit names; without a kit it opens nothing. The note has its own key.
- **"Finished" only prepares the evening close.** Marking a task done keeps the rule of [ADR 0016](0016-marking-tasks-done.md).
- **Nothing reminds.** A place is shown when the user opens the panel. What is planned for now comes first, and after the day is closed the place waits until the next day.

## Consequences

- The lines are not visible in Obsidian or on the phone, and are lost with the computer's local state.
- A renamed task note loses its line.
- "Back to it" returns to the workspace where the task was started; it cannot restore a position inside an application.

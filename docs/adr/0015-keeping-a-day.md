# ADR 0015 — The panel may move existing tasks, when the user keeps a day

## Status

Accepted, 2026-12-26, by the user, with change 0020. KEEP THIS DAY and the draft on opening were replaced on 2026-12-29 by [ADR 0025](0025-one-list.md); the limits on what may change hold.

## Context

Until now Perseverance only created tasks ([ADR 0010](0010-planning-assistance-before-outcome.md)). [ADR 0013](0013-quickshell-home.md) asks for a separate decision before the panel moves a task. Planning a day inside the panel is not possible without one: a loose end could not become part of the day.

## Decision

- **KEEP THIS DAY is the permission.** The panel may change the day, time and length of existing tasks only then, and only for the items shown. Leaving the view changes nothing.
- **Only three fields may change:** the scheduled day and time, the time estimate, and TaskNotes' modification date. Every other byte of the note stays. When a field is written in a way that cannot be changed with certainty, the note is refused and reported.
- **A note that changed since it was read is left alone** and reported.
- **It can be undone.** The previous content is stored privately before the first note changes. Undo restores a note only if nobody edited it since.
- **Repeating tasks are shown but not moved.** Marking a task done has its own decision: [ADR 0016](0016-marking-tasks-done.md).
- **Opening the Plan view is the request for a draft.** It sends the goals note, open task titles with their dates, projects and lengths, finished-task dates per goal, and the time to ChatGPT, as the planner does. Texts of caught thoughts are not sent, only the titles of plans the user has not decided on. A8 still applies to anything the system would start by itself.

## Consequences

- A wrong suggestion costs a press to refuse; nothing is written because a model said so.
- The private undo file holds the text of the notes changed last, until the next kept day or undo.
- TaskNotes and Obsidian see these changes like edits by any other program.

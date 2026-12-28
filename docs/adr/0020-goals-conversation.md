# ADR 0020 — A conversation in the panel may change goals and tasks, one accepted change at a time

## Status

Accepted, 2026-12-28, by the user, from three clickable versions. He chose the conversation with the changes beside it, one quiet line on home, and that only what he asks to be remembered is kept.

## Context

The terminal planner ([ADR 0010](0010-planning-assistance-before-outcome.md)) can replace the whole goals note and create tasks. He wants to talk about his goals in the panel and to change them there, tasks included. Until now the panel changed existing tasks only when a day was kept or closed ([ADR 0015](0015-keeping-a-day.md), [ADR 0016](0016-marking-tasks-done.md)).

## Decision

- **ACCEPT is the permission,** for the change on that card and nothing else. ACCEPT ALL covers the cards that are waiting.
- **The goals note may change by the line:** a line or milestone added, changed or removed, a goal added, renamed or moved to the background part, and something to remember. The code makes the change; the model never supplies the note. The other lines stay as they are.
- **Tasks may be created, moved, given a length, let go or renamed.** ADR 0015's limits hold: only the named fields, a note that changed meanwhile is left alone, repeating tasks are not touched. Marking a task done stays with CLOSE THE DAY.
- **Renaming a task renames its file** where TaskNotes keeps titles in file names. It is refused when another note links to it, because only Obsidian changes the links along.
- **Every accepted change has its own UNDO** while the conversation lasts.
- **Sent with each message, to ChatGPT:** the goals note, names, days, lengths and projects of open tasks, the last finished day of each goal, and the conversation with its accepted, waiting and refused changes. Nothing is sent before his first message.
- **The conversation is not stored.** Something that will matter later becomes a line in the background part of the goals note, if he accepts it.
- **Home may show one line without being asked:** "Still right?" under one goal, when nothing was finished for it in three weeks. No model writes it, it does not notify, and YES silences it for three weeks.

## Consequences

- The private undo file holds the text of the notes changed in the last conversation, until the next one writes something.
- With ChatGPT only: the planner's choice of Claude has no counterpart here. The planner stays until he says this replaces it.

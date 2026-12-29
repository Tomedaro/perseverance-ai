# ADR 0020 — A conversation in the panel may change goals and tasks, one accepted change at a time

## Status

Accepted, 2026-12-28, by the user, from three clickable versions. He chose the conversation with the changes beside it, one quiet line on home, and that only what he asks to be remembered is kept. Extended the same day: the same conversation also covers what he wants from life, with whole goals on one card, instead of a second mode. On the same day he added Claude as a choice and had the terminal planner removed.

## Context

The terminal planner ([ADR 0010](0010-planning-assistance-before-outcome.md)) can replace the whole goals note and create tasks. He wants to talk about his goals in the panel and to change them there, tasks included. Until now the panel changed existing tasks only when a day was kept or closed ([ADR 0015](0015-keeping-a-day.md), [ADR 0016](0016-marking-tasks-done.md)).

## Decision

- **ACCEPT is the permission,** for the change on that card and nothing else. ACCEPT ALL covers the cards that are waiting.
- **The goals note may change by the line:** a line or milestone added, changed or removed, a goal renamed or moved to the background part, something to remember, and a whole goal (why, how he would know, milestones, and its first task, which is written together with it). A goal that is there already is only added to; its "There when" line can be replaced.
- **"What I understood"** replaces the lines under `## Where I am going` in the background part, and shows the old ones. This is why no conversation has to be stored: the next one reads the note. It is sent wherever the goals note is sent, so also when a day is planned.
- **A milestone is marked as reached** by a press on home or in the conversation, with UNDO.
- **The rest of the note:** the code makes the change; the model never supplies the note. The other lines stay as they are.
- **Tasks may be created, moved, given a length, marked done, let go or renamed.** ADR 0015's limits hold: only the named fields, a note that changed meanwhile is left alone, repeating tasks are not touched. Done writes what CLOSE THE DAY writes ([ADR 0016](0016-marking-tasks-done.md)), with the day he says he finished it, and only when he says so.
- **What follows is the same as in TASKS** (`change.follow`): a started task that is done, let go or moved away is not started any more, the day counts as planned, and something to say is prepared. UNDO of a card gives the start and the line back, unless another accepted card still ends it or he has done something with the task since.
- **Several tasks may be put under a goal with one card.** Each task note gets the project of the goal, beside those it has; a goal without one gets a project with its own name. All of them or none, and one UNDO. Before this the conversation could only say in words what belongs together, and nothing came of it.
- **What the model says could be different, it puts on a card in the same answer,** instead of asking whether it should. The card is the question.
- **Renaming a task renames its file** where TaskNotes keeps titles in file names. It is refused when another note links to it, because only Obsidian changes the links along.
- **Every accepted change has its own UNDO** while the conversation lasts.
- **ChatGPT answers, or Claude,** through his own subscription to each. He turns a switch in the conversation; it stays as he left it and nothing else turns it, also not a usage limit. It counts for this conversation only: planning, thoughts, "I'm stuck" and speaking stay with ChatGPT.
- **Sent with each message, to the one that is chosen:** the goals note, names, days, lengths and projects of open tasks, the last finished day of each goal, and the conversation with its accepted, waiting and refused changes. Nothing is sent before his first message.
- **The conversation is not stored.** Something that will matter later becomes a line in the background part of the goals note, if he accepts it.
- **Home may show one line without being asked,** under one goal: when a milestone was reached, what the next one needs; or "Still right?" when nothing was finished in three weeks. No model writes it, it does not notify, and one press silences it.

## Consequences

- The private undo file holds the text of the notes changed in the last conversation, until the next one writes something.
- Turning the switch in the middle sends the other one the whole conversation so far. The line beside the switch says so.

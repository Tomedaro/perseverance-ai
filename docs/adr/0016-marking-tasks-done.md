# ADR 0016 — The panel may mark tasks done, when the user closes a day

## Status

Accepted, 2026-12-27, by the user, with change 0021. Extended on 2026-12-28 at his request: ACCEPT on a card of [the conversation](0020-goals-conversation.md) that says "done" is a permission too, for that task.

## Context

[ADR 0015](0015-keeping-a-day.md) lets the panel move tasks when a day is kept, and leaves marking them done to its own decision. Goals show progress only from completions recorded in TaskNotes.

## Decision

- **CLOSE THE DAY is the permission,** for the tasks the user marked in that view and no others. A task is never marked done from its time passing, a Start click or observed activity.
- **DONE writes two fields** besides TaskNotes' modification date: the status, set to the first one TaskNotes is configured to count as completed, and the completion date. If the status is not where the settings say, the note is refused.
- **TOMORROW and LET GO** change only the scheduled day. Let go is remembered on the laptop, not in the vault.
- **ADR 0015's limits hold:** every other byte stays, a note that changed since it was read is left alone, and undo restores what nobody edited since.
- **Repeating tasks are not changed.** TaskNotes finishes one occurrence and moves the next, which only it should do.

## Consequences

- TaskNotes sees an edit by another program: actions it runs on its own Complete command, such as stopping a running timer, do not happen.
- A completion says that the user marked it, not how it went. That stays with Phase 3 (Outcome).

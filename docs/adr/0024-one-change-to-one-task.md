# ADR 0024 — A task can be changed wherever it is seen

## Status

Accepted, 2026-12-29, asked for by the user: "I cannot mark something as done neither in Caught nor in Day", and to work out which room has which function. He asked for the install the same day, after the description and pictures. Extends [ADR 0016](0016-marking-tasks-done.md), which allowed DONE only when a day is closed or in the conversation.

## Context

What could be done with a task depended on the room it was met in. A finished thing had to wait for the evening, and FINISHED on the Coach card only prepared that. When he told the Council in DAY that something was bought, it could only answer that it cannot mark it.

## Decision

- **A press on DONE is the permission, for that one task, in every room.** The same for LET GO, another day, NO DAY and a length. It is written at once, told, and UNDO stands beside it. FINISHED on the Coach card became DONE and writes too.
- **The limits of ADR 0015 and 0016 hold:** only the named fields, every other byte stays, repeating tasks are left to TaskNotes, a note written in an unusual way is refused, and undo refuses when the note changed since. One step can be undone, not a history.
- **What several notes at once need stays a view with one button:** KEEP THIS DAY and CLOSE THE DAY write nothing before it. The evening shows as done what was marked during the day.
- **The Council never marks anything.** Told in DAY that something is done, it names the task, and that row gets a lit DONE to press.
- **+ TASK makes a loose end from his own words,** without a model. A name too long for a file is shortened, and the whole text stands in the note.

## Consequences

- A slip is one press away from a wrong completion. UNDO is shown for fifteen seconds.
- A goal lights up at once instead of in the evening, so the evening has less to do. If he stops closing days because of it, that is an answer and not a fault.

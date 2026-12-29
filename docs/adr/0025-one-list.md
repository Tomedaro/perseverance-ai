# ADR 0025 — One list, written as it is ticked

## Status

Accepted, 2026-12-29, by the user ("go"), after an unflattering review he had asked for; tried in the preview and installed at his word the same day. Replaces KEEP THIS DAY of [ADR 0015](0015-keeping-a-day.md) and CLOSE THE DAY of [ADR 0016](0016-marking-tasks-done.md). Their limits on what may change in a note hold.

## Context

In three days he planned two days and closed none. The same tasks stood among the loose ends, in the plan and in the evening close, each with its own rules and its own undo. Since DONE is written at once ([ADR 0024](0024-one-change-to-one-task.md)), closing a day had almost nothing left to do. With nothing planned, the big button on a tired evening said PLAN THE DAY.

## Decision

- **A tick is the permission** to put that one task on the day, with a time; a press on a time, a length or TAKE IT likewise. A new task from a suggestion is written only by TAKE IT.
- **No view writes several notes.** So there is one undo, for the last change, wherever it was made.
- **ChatGPT is asked for suggestions only by a press or a sentence.** Opening the list sends nothing. Plans in caught thoughts are no longer sent along: they are decided where they were caught.
- **Resting is an answer.** With nothing planned NOW offers one small thing and RESTING, equally large. Resting is remembered on the laptop until the night is over; until then nothing is offered and no pause comes up. Starting something ends it.
- **What is small is decided by code, not by a model:** first what is known to take fifteen minutes or less, then what serves a goal, in the order of the goals. Of anything longer, five minutes are offered.

## Consequences

- The evening reminder is gone, and with it the question how the day went. Looking back shows it.
- Whether the pause helped is asked in [looking back](../features/past.md), still at most once in seven days.
- A tick picks a time nobody chose. NO TIME takes it away; the pause and the phone only know what has one, or was started.

# Change 0021 — Close the day inside the home panel

Status: approved by the user on 2026-12-27 ("Yes, build the evening close"), including marking tasks done. Accepted live the same day; see [evidence](EVIDENCE.md).

## Why

The 19:00 reminder still opened the terminal conversation. Nothing in the panel could finish a task, so goals never lit up from it and yesterday's tasks piled up as loose ends.

## Behavior

- **`e`, the CLOSE THE DAY key (from 18:00 to 04:00) or the evening reminder** opens the closing view: the day as a landscape, and what it held.
- **One press per unfinished task:** DONE, TOMORROW or LET GO. With the keys `d`, `t` and `l` the selection moves on to the next one. A second press takes the choice back.
- **What is not marked stays as it is.** Nothing has to be explained.
- **SOMETHING ELSE I DID** lists the loose ends, for what was finished without being planned. It is open at once when nothing was planned.
- **CLOSE THE DAY is the only thing that writes.** After it, the panel names the goals that moved, and offers PLAN TOMORROW and UNDO.
- **Until 04:00 the evening before is closed,** with its own date.
- No model is asked and nothing is sent. It works offline.

## What is written

[ADR 0016](../../docs/adr/0016-marking-tasks-done.md) sets the limits.

| Choice | Fields |
|---|---|
| DONE | the status TaskNotes counts as completed, and the completion date |
| TOMORROW | the scheduled day; the time stays |
| LET GO | the scheduled day is removed; the task leaves the loose ends until it changes |

## Reminder

At 19:00, "Close the day". It is skipped when the day is closed, tomorrow is kept, or a planning conversation started that evening.

## Not included

Repeating tasks and time blocks (shown, not changed), comments or mood, streaks, scores, creating a finished task that was never written down, and closing the day on the phone.

## Acceptance

1. Offline tests: only the allowed fields change; undo; a crash between two tasks; changed notes; after midnight; closing twice; repeating tasks refused.
2. The panel check closes a day by keyboard and pointer, undoes it, and goes on to tomorrow.
3. Live: the user closes a day, and a finished task lights its goal.

## Trial

It runs with the Plan view's two weeks (change 0020). It has failed if fewer than four days are closed.

## Rollback

Revert the commit and point the evening reminder at `perseverance-open`. Finished tasks stay finished.

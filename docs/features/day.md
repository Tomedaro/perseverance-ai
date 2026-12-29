# Plan the day, close the day

## Plan (`p`, or the 09:00 reminder)

- **He chooses a few things, the times are found.** Three at most (`things` in `settings.py`), besides what repeats; TaskNotes itself can hold more, and a day that does is shown as it is. He chose this on 28 December 2026 over dragging into hours and over talking it through.
- What is scheduled is chosen already. The Council fills the rest with suggestions, each with one reason, and none when the day is full. From 21:00 it plans tomorrow.
- **One line** ("I'm tired", "only an hour") changes suggestions, never what he scheduled himself.
- A flag can be dragged, ⇧ ← → moves the selected thing by quarter hours, and RIGHT NOW puts it at this very minute. A press on the length changes it.
- **DONE** on a row (`d`) is written at once, and `l` lets go; the rest of the draft stays as it is. Told "that is bought", the Council names the row, and its DONE lights up. It never marks anything itself. [ADR 0024](../adr/0024-one-change-to-one-task.md)
- **KEEP THIS DAY** writes the plan and nothing before it: day and time, length, and TaskNotes' modification date. Repeating tasks are shown and not moved. [ADR 0015](../adr/0015-keeping-a-day.md)
- Without ChatGPT, everything except suggestions and sentences works.

**Sent to ChatGPT** when the view opens or a sentence is given: the goals note, open task titles with dates, projects and lengths, the last finished day of each goal, titles of caught plans, and the time. At most 40 calls a day, shared with "I'm stuck" and [something to say](start.md#something-to-say), which is prepared after KEEP THIS DAY.

## Close (`e`, or the 19:00 reminder)

- One press for each task: DONE, TOMORROW or LET GO. What is not marked stays as it is; what was marked done during the day is there as done. Until 04:00 the evening before is closed.
- **CLOSE THE DAY** writes: for DONE the first status TaskNotes counts as completed and the completion date; for TOMORROW the scheduled day; for LET GO the archive tag. Repeating tasks are not changed, because only TaskNotes should move the next occurrence. [ADR 0016](../adr/0016-marking-tasks-done.md)
- No model, nothing sent.

Both can be undone until the next one is written. The undo file holds the text of the notes changed last.

## On trial until 10 January 2027

It has failed if fewer than four days were kept, or fewer than four closed. Then change the approach instead of adding to it. The days are in `~/.local/state/perseverance-ai/day/days.json`.

Not seen live yet: a goal lighting up from a closed day, and TaskNotes in a running Obsidian showing such a task as finished. Time blocks in tomorrow's daily note are not shown.

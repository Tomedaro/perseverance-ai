# Tasks

Every open task in one list (`p`, or the 09:00 reminder). It replaced loose ends, planning a day and closing it on 29 December 2026: the same tasks stood in three places that worked differently, and nobody closed a day.

- **A tick puts a task on the day** (space, or its box), at the first free time from the morning on; again takes it off. There is nothing to keep and nothing to close: each press is written at once, told, and UNDO stands beside it. [ADR 0025](../adr/0025-one-list.md)
- **What is not done stays.** The next day it is a loose end that says which day it is from. Nothing asks about it.
- **From `late` on** (21:00 in `settings.py`) the day is tomorrow: what today still held stands apart, and one tick takes it over.
- A flag can be dragged and ⇧ ← → moves the selected thing by quarter hours; the time is written once it stands still. Under MORE: another day, a part of the day, right now, a length, its note, what START opens, LET GO.
- More than three (`things` in `settings.py`) is allowed and said. What was finished today is one line, planned or not. Loose ends are folded from the sixteenth on, later days wholly. A due date that has passed is not shown: it says nothing he could still do.

## Suggestions

- **Only when he asks:** SUGGEST (`s`), or a sentence ("only an hour", "I'm tired"). Until 29 December opening the view was the request. Each has a time, a length and one reason, and waits above the list for TAKE IT or NO. No more than the day has room for.
- Told that something is done, the Council names it, and the DONE of that row lights up. It marks nothing itself.
- **Sent to ChatGPT:** the goals note, open task titles with dates, projects and lengths, the last finished day of each goal, what he refused just now, and the time. At most 40 questions a day, shared with "I'm stuck" and [something to say](start.md#something-to-say). The list works without it.

## On trial until 12 January 2027

It has failed if he still keeps his real list somewhere else, or if fewer than five tasks were ticked or done here in the two weeks. Then ask what is in the way before changing the view. The days something was put on are in `~/.local/state/perseverance-ai/day/days.json`.

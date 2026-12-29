# The panel and its rooms

What the panel shows on Super+I. Looking around changes nothing; what a press writes can be undone.

|Room|Where|What for|
|---|---|---|
|NOW|the middle|One task and one button|
|CAUGHT `c`|left, behind you|Deciding what becomes of what came in: [thoughts](catch.md), and every open task that is not in today|
|DAY `p`, `e`|right, ahead|[Plan the day, close the day](day.md)|
|GOALS `g`|above|Goals, and [the conversation](talk.md) behind them|
|ATTIC `a`|above CAUGHT, beside GOALS|[Everything caught, found again; the evening round](attic.md)|
|LOOK BACK `b`|below, a step away|[What was, and the trend](past.md)|

He chose this on 28 December 2026 from three versions, over tabs and one long page. The names stand in the frame on the side where the room lies; the arrow keys, the letters and 1 to 6 lead there, Esc leads to NOW and from NOW closes the panel.

- **A room says where it lies** (`Room.qml`: name, door, letter, place). The frame, the arrows, the numbers and the way a room slides in follow from that. A new one is a file and an entry in `rooms` of `shell.qml`. Two views may share a place, such as planning and closing; the one without a door is entered from inside.
- **One subject, one filled button and at most one text field for each room.** Home had grown to nine subjects on 1,500 pixels, and he called it a mess. What does not fit goes into another room, not onto NOW. The attic has a button for each thing in it; there the things themselves are the subject.
- **LISTEN stays on NOW:** his choice, against the proposal to move it.

## What each room is for

|Question|Room|
|---|---|
|What do I do now?|NOW|
|What becomes of this?|CAUGHT|
|What fits into this day, and how did it go?|DAY|
|Where is this going, and what belongs to it?|GOALS|
|Where was that thing I caught?|ATTIC|
|What was?|LOOK BACK|

**What can be done with a task depends on the task, not on the room** ([ADR 0024](../adr/0024-one-change-to-one-task.md), `change.py`). A room shows first what its question needs, and the rest under MORE. The letters mean the same everywhere:

|Letter||
|---|---|
|`↵`|START; in DAY, into the day or out of it|
|`d`|DONE, at once. A repeating task has no DONE: TaskNotes moves it on|
|`m`|More, in NOW and CAUGHT: another day, how long it takes, its note, what START opens, LET GO|
|`t`, `l`, `o`|Tomorrow (NOW, CAUGHT), let go, open its note|
|`u`|Takes the last change back, while UNDO is shown|

In the closing view `d`, `t` and `l` mark a row, and CLOSE THE DAY writes them all. A new thing to do with a task goes into `change.py` and `TaskMore.qml`, then every room has it.

## NOW

- It offers, in this order: the task that was started or left, what is planned around now, the next thing today, the loose ends. `x` offers the next one. With two tasks at the same time it asks and picks none.
- With nothing planned it leads to the plan, and from the hour called `late` in `settings.py` to closing the day.

## What is shown

- **Loose ends** (in CAUGHT) are unfinished tasks from earlier days and tasks without a day. All of them are there; from the sixteenth on they are folded. Below them, folded, what waits for a later day. A due date that has passed is not shown: it says nothing he could still do.
- **+ TASK** beside the line for thoughts makes a loose end of it, without asking anybody.
- **LET GO** archives a task as TaskNotes does, by adding its archive tag: it leaves the lists there too, the note and its day stay, and unarchiving it in Obsidian brings it back. If TaskNotes is set to move archived notes to a folder, Perseverance does not move them.
- **Skipped in TaskNotes** means gone from today, for one occurrence or the whole task.
- **A calendar entry that makes no sense** (an end before its start, for example) is left out and its note is named; the rest of the day stays. A task note that cannot be read stops the view instead, because it could be the one planned for now; the note is named too.
- Up to 5000 task notes are read, finished ones included. Above that the panel says so instead of showing half a plan.

## Goals

- In `Perseverance/Goals.md`, every `##` heading is a goal until a second `#` heading; what follows is background. `- [ ]` lines under a goal are its milestones. They change in Obsidian, in the [conversation](talk.md) when he accepts it, or by a press on the next one: REACHED.
- A goal's projects are the user's choice; until then, the project with its name. The choice is kept by heading, so a goal renamed in Obsidian is a new one; the conversation takes the choice along.
- **`▸ 11 open tasks`** under a goal lists them, those with a day first, each with START, DONE and NOTE. A goal without milestones or a next step leads into the [conversation](talk.md) with that question.
- A goal glows from completions in TaskNotes: today, yesterday, then fading over about a week. Decided in [ADR 0013](../adr/0013-quickshell-home.md).

## Local state

`~/.local/state/perseverance-ai/home/`: `change.json` (the note as it was before the last change, for UNDO), `goal-links.json` (heading → projects, `null` = not a goal), `goal-asked.json` ([the line under a goal](talk.md#the-line-under-a-goal)), `resume.json` ([start](start.md)).

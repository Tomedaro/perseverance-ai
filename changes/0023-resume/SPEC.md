# Change 0023 — Resume: come back to where you stopped

Status: approved by the user on 2026-12-27 ("Looks great! Keep the lines private for now… Build."), from a clickable mock-up. Accepted in the preview the same day ("It works, feels right!"); see [evidence](EVIDENCE.md).

## Why

"Resume" was the earliest scene of the user's product design that did not exist. Coming back to a task meant working out again where to begin. And START was missing from almost every task: without a Start kit the panel could only open the note in Obsidian.

## Behavior

- **START works for every task**, also for loose ends. It goes to a fresh workspace and opens what the project's Start kit names. Without a kit nothing is opened. NOTE (`o`) opens the task note.
- **While a task is started**, home shows it first: BACK TO IT returns to its workspace, STOP HERE (`s`) asks for one line about what comes first next time. The line may stay empty. IT'S FINISHED marks it for the evening close.
- **Afterwards** home shows the last place first, with its line: CONTINUE (`n`, or Enter) starts the task again. The line can be changed, the place forgotten, and the last step undone.
- **Something planned for now comes first;** the place waits below it. Other tasks show their line under their title.
- **After seven days** the card asks whether this is still the right next step.
- **A start nobody stopped** becomes a place the next day, labelled as a start.
- **In the evening close,** a task called finished is already marked DONE. A task moved to tomorrow keeps its line, and the line can be written or changed there (`w`). DONE and LET GO end a place. After closing, the panel says where tomorrow starts and does not invite back to work.
- **The landscape** shows a small fire where the user stopped.
- `perseverance-panel-toggle MONITOR WORKSPACE resume` opens home and asks at once when a task is started, for a shortcut of its own (Super+N).

## What is stored

[ADR 0017](../../docs/adr/0017-return-points.md) sets the limits. One private file, `resume.json`, in the panel's local state: the started task with its time and workspace, one line per task (300 characters, the latest 100 tasks), what was called finished today, and one step of undo.

## Not included

Choosing or learning which applications a task needs, a coach window during work, positions inside applications, reminders, and the phone.

## Acceptance

1. Offline tests: any task can be started and no note is opened; one line per task; undo; a start left overnight; finished only for that evening; damaged files; closing and undoing a day; lines in no prompt and no note.
2. The panel check walks through start, stop, undo, back, continue, closing the day and the next morning.
3. Live: the user stops a task and continues it another day.

## Trial

It has failed if, after two weeks, places are saved but not continued, or not saved at all.

## Rollback

Revert the commit. The file is ignored by older versions.

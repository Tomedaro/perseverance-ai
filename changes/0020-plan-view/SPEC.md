# Change 0020 — Plan the day inside the home panel

Status: approved by the user on 2026-12-26, with the screens. Built; live acceptance pending, see [evidence](EVIDENCE.md).

## Why

PLAN opens a terminal conversation with an empty prompt, and it goes unused: from 14 to 26 December 2026 the user dismissed all 7 reminders that appeared, and no planning conversation was saved after at least 21 December. He asked for planning to be part of the app, "in a beautiful and smart manner".

## Behavior

- **PLAN (`p`) opens a view in the panel.** What is already scheduled today is there at once. A draft of at most three suggestions from goals, loose ends and caught plans follows, each with one reason.
- **It plans today or tomorrow.** From 21:00 it opens on tomorrow, because little of today is left. This was added while building.
- **The day is a landscape.** The sun stands above the current time on the hour line, and each task is a flag at its time. After the day is kept, the same landscape heads the home panel.
- **Every item can be changed:** moved by key, button or dragging; given a length; left out; or added from the loose ends.
- **A sentence changes the draft** ("less", "only the evening"). It changes suggestions, never what the user scheduled himself.
- **The user says how much time he has.** The view compares it with the planned total. When the day is already full, nothing is suggested, and it asks what can wait.
- **KEEP THIS DAY is the only thing that writes.** Leaving the view changes nothing. After keeping, UNDO restores what was there.
- Without ChatGPT, everything except suggestions and sentences works.

## Changing existing tasks

The user agreed on 2026-12-26 that the panel may change the day and time of existing tasks, only when he presses KEEP THIS DAY. Until now Perseverance only created tasks. [ADR 0015](../../docs/adr/0015-keeping-a-day.md) sets these limits:

- Only `scheduled` and, when the user set a length, `timeEstimate` change, plus TaskNotes' own modification date. The rest of the note stays byte for byte.
- A note that changed since the view read it is left alone and reported.
- Marking tasks done is not included and needs its own decision.

## Privacy

As with today's planner, a draft sends the goals note, open task titles with their dates and lengths, and the time to ChatGPT. Pressing PLAN is the request; nothing is sent before it. Private thoughts are never included.

## Goals

Suggestions can serve a goal only if it is linked to a project. None of the three headings in the goals note matches one today. The view offers the link once, and the user confirms it.

## Not included

Automatic rescheduling, extra reminders, streaks, the evening close, "if it goes wrong" lines, days after tomorrow, and planning on the phone.

## Acceptance

1. Offline tests: only the allowed fields change; a changed note is refused; undo; a crash between two tasks; repeating tasks are not moved; an invalid or overfull draft from the model is not shown.
2. The panel check drives the view by keyboard and pointer, also without a connection.
3. Live: the user keeps a day with one moved loose end, and undoes it.

## Trial

Two weeks from first live use. It has failed if the user keeps fewer than four days.

## Rollback

Revert the commit; PLAN opens the terminal planner again. Kept days stay.

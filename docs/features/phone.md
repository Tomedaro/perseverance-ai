# Today on the phone

One card with one thing on it, in a [Tasker project](../../phone-catch/README.md) of its own. What the phone may do: [ADR 0027](../adr/0027-today-on-the-phone.md).

|He does|It means|Why this move|
|---|---|---|
|throws the card up|done|over the hills; the sun rises behind it|
|pushes it down|tomorrow|below the horizon; the sun sets|
|pushes it down to the edge|let go|the same way, further|
|pushes it left|the next one|TASKS lies on that side in the panel|
|pushes it right|a thought to [catch](catch.md)|CAUGHT lies on that side|
|taps it|start: opens the application, or something to say||
|twists the phone, or taps twice|turns the card over|everything is on its back|
|shakes it|takes the last thing back||
|lays it on its face, with nothing planned|rest|he has put it away|

- **The word for a move stands where the card was,** before he lets go; back again and nothing happened. A move he has made three times is no longer explained below.
- **In front** is what is planned for now, then what is still to come today, then what has no time or is past it. After that one small thing after another, in the order the laptop gives.
- **On the back** is every open task. A tick puts one on today, a press on its name brings it to the front. Repeating tasks are missing: only TaskNotes moves them on.
- **Something to say** has the example on its back, and the field for a missing word. Thrown up, it is said and the task is done.
- **A lamp on the path** for each thing finished this evening. No number, and none is missing when there is none.
- **Files:** `tasks.json` from the laptop, `changes/` from the phone, each with one writing device (`python/ai_system/phone.py`, `phone-catch/today.js`). The panel takes the changes before each look and every ten minutes. What the phone remembers is Tasker's variable `TodayMe`.
- **Motion** reaches a page only from a secure address, so this one is given one of its own that leads nowhere. How a shake, a twist and a walk are told apart is `Hand` in `today.js`; the numbers are estimates until he has tried them.

**PAI Today Try** is the same card with made-up tasks; it writes nothing.

## On trial until 19 January 2027

It has failed if he opens it on fewer than five days at work, or goes back to pressing buttons elsewhere because the moves are not reliable. A move that goes off by itself is changed or removed at once.

Not seen yet: any of it on his phone, whether Tasker's page gets the motion, and whether it may vibrate.

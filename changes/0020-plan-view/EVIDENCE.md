# Change 0020 — evidence

## Offline, 2026-12-26

- **Engine:** `tests/day_smoke.py` uses the real TaskNotes reader on scratch vaults. It covers today and tomorrow, repeating tasks, drafts that do not fit, a sentence that changes the draft, no connection, the daily limit, keeping (every other byte compared), undo, undo after later edits, a crash between two tasks, changed notes, taken titles and unusual frontmatter.
- **Panel:** `dev/panel-check.sh` opens the view as the reminders do, moves and drags a suggestion, types a sentence, opens the loose ends and keeps the day. Exactly one note changes, nothing changes before, and undo restores it. It also opens the view without a connection.
- **Picture:** the landscape takes about 17 ms to draw, once a minute.

## On a copy of the user's vault, 2026-12-26

All 12 open tasks were moved to one day with a time and a length. The reader reported every new value; undo made the copy identical to the original. Taking them off the day again also worked for all 12. The vault itself was not touched.

## Real model, 2026-12-26

Three drafts for a scratch day, about 8 seconds each: a plain one, "I slept badly, and I only have two hours in total" (one 15-minute suggestion beside a 90-minute appointment), and a request in French (three suggestions, answered in French). All suggestions fit. One small sample; it says nothing about whether the plans help.

## Live, 2026-12-26

The user tried the view in the preview: "It works, looks beautiful!" He asked for it to be installed. The two-week trial starts with his rebuild.

## Not yet observed

- The morning reminder opening the installed view. The view itself is installed and works, as the user reported on 2026-12-27.
- Time blocks in tomorrow's daily note are not shown: the reader covers today's and yesterday's.
- The evening reminder opened the terminal planner; [change 0021](../0021-evening-close/SPEC.md) replaces that.

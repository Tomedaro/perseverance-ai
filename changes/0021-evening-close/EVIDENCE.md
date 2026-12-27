# Change 0021 — evidence

## Offline, 2026-12-27

- **Engine:** `tests/day_smoke.py` closes days with the real TaskNotes reader on scratch vaults: every other byte compared, undo, a crash between two tasks, notes changed or removed meanwhile, closing twice, closing with nothing marked, after midnight, repeating tasks, and TaskNotes settings with other statuses or field names. `tests/reminders_smoke.py` covers the reminder.
- **Panel:** `dev/panel-check.sh` opens the view as the reminder does, marks a task by pointer and key, ticks a loose end and closes the day. Exactly those two notes change, and nothing changes before. UNDO restores them, and PLAN TOMORROW opens the Plan view. It also opens the view after midnight on a day with nothing planned.
- **Found and fixed by that check:** a pressed row was rebuilt before it returned the keyboard focus. The Plan view's add list had the same order.

## On a copy of the user's vault, 2026-12-27

All 13 open tasks were closed as done, as tomorrow, as let go, and mixed. Each time 13 notes changed, the reader reported the new state, and undo made the copy identical to the original. The vault itself was not touched.

## Not yet observed

- Closing a real day, and a goal lighting up from it.
- TaskNotes in a running Obsidian showing a task finished this way.
- The evening reminder opening the view.

# ADR 0027 — The phone may change a task, and holds a few things to say

## Status

Accepted, 2026-12-29, by the user, on the board about the phone: the names of the open tasks, finishing and moving them from there, a few French questions in advance, and later hearing him there too. He chose one thing in front with the whole list behind it, and moves of the hand instead of buttons.

## Context

At work and on the way home the phone is with him and the laptop is not. Until now the phone could catch a thought and knew only the times of the plan. The phone cannot reach the laptop: both only share a synced folder.

## Decision

- **A throw of the card, or a tick on its back, is the permission** for that one change: done, let go, another day, no day. The laptop writes it into the note when it wakes, without asking again. The limits of [ADR 0024](0024-one-change-to-one-task.md) hold.
- **The phone never writes a note.** It leaves one small file for each thing he did. The laptop does each once, in his order, with the moment he did it.
- **A note that is not the one the phone knew is left alone,** and the phone says so. So the later change on the laptop wins, never silently.
- **Taking back works at any time** while the way back is kept: before the laptop saw the change, neither is done; afterwards the note gets its old text, if nobody changed it since. UNDO on the laptop never means something done on the phone.
- **ChatGPT may prepare up to three exercises for each language in advance,** by itself, while the panel runs: the same question with the same data as in [ADR 0019](0019-preparing-something-to-say.md), only for a language he said yes to. After a failure it waits for an hour. They lie in the vault, because there is no other way to the phone.
- **The motion of the phone is read only while the card is open,** by the page itself. Nothing of it is kept or sent.
- **Rest counts on both.**

## Consequences

- The laptop shows what was done on the phone only after both have synced. On the phone it counts at once.
- The names of all open tasks lie in one more file in the vault. The notes themselves were there already.
- Hearing him on the phone is allowed and not built: the recording would have to travel to the laptop and be deleted on both.

# Change 0017 — Read the TaskNotes 5.2 task format

Status: 2026-12-25, a repair within the design and logic work the user asked for; see [evidence](EVIDENCE.md).

## Why

TaskNotes updated itself in the vault from 5.0.5 to 5.2.0 on 2026-12-25 at 14:57. Its task type now implements `tasknotes.task` 0.3.0-rc.7. The reader accepts only rc.6, so the home panel lost the whole plan, and said "Couldn't read the full plan" with a Retry that could not help.

## Behavior

- The reader accepts rc.6 and rc.7. The only difference between the two contracts is that `due`, `scheduled`, `dateCreated` and `dateModified` may also be date-times without a zone. Those are read in the local zone, as the vault's existing ones already are.
- Any other version still fails closed: no partial plan. The panel then says "TaskNotes changed its format. Perseverance needs an update to read it."

## Acceptance

1. The same tasks give the same result under rc.6 and rc.7, and a zoneless time resolves in the local zone.
2. An unknown version reads nothing and gives the specific message.
3. The offline gate passes.
4. The real vault reads completely again, unmodified.

## Non-goals

Accepting unknown versions, updating the pinned `mdbase-tasknotes`, and stopping TaskNotes from updating itself.

## Rollback

Revert the commit. On a vault with the new format, the panel is empty again.

# Change 0004 — Correct TaskNotes discovery/error isolation

## Authority and problem

The user approved correcting the Phase 1 discovery boundary. `TaskNotes/Tasks` is the configured primary creation folder but not an exclusive task location. TaskNotes uses the configured `task` tag; task identification can include tags in frontmatter or the note body. The current whole-collection mdbase query aborts on malformed unrelated notes and can omit body-tagged tasks outside the default folder.

## Desired behavior

- Discover TaskNotes-tagged tasks in the default folder and elsewhere in the vault using configured identification semantics, not an assumed exclusive folder. Preserve explicit mdbase task types and configured exclusions.
- Ordinary malformed, demonstrably unrelated notes must not block valid task evidence. Do not treat parser failure alone as proof of irrelevance.
- Malformed or unreadable records inside the primary task folder, current daily-note inputs, or records whose task relevance cannot be ruled out fail closed. No incomplete result may masquerade as complete; never infer that no current plan exists from uncertain evidence.
- For an invalid-frontmatter note outside primary/current-day inputs, classify as unrelated only where bounded raw text and conservative encoding/alias checks rule out the configured task/type marker; otherwise report incomplete. Do not print note content or expose task names in diagnostics. Legitimate tagged tasks anywhere remain discoverable.
- Preserve bounded reads, read-only mount, no network/cache/recovery writes, prior calendar/timeblock/recurrence/ambiguity protections. No note edits, personal data exports, task migrations, user settings changes, or deployment.

## Scope

Collector, narrowly scoped dependency reader patch if needed, synthetic fixture/test coverage, Phase 1 documentation/evidence. No product loop, model, observation, or unrelated refactor.

## Acceptance

Synthetic end-to-end cases must demonstrate: valid timed task in primary folder; valid frontmatter-tagged and body-tagged tasks outside folder; unrelated malformed ordinary note and template do not block; malformed task inside primary folder and malformed tagged/encoded/ambiguous note outside remain incomplete; relevant malformed daily input remains incomplete; scanner/I/O failure remains incomplete; existing task/timeblock/recurrence/limits tests pass. Run the complete isolated gate once, then the live read-only summary without leaking labels/body; record exact observed status. If uncertainty remains, record it and do not silently claim global completeness.

## Rollback

Revert the scoped source commit. No vault or service state changes are permitted.

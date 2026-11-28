# Change 0004 — Task discovery evidence

## Change

`integrations/tasknotes/read.ts` no longer runs one whole-vault mdbase query that aborts on any unreadable note. It scans every record (scanner failures still throw), skips configured TaskNotes excluded folders, and reads each note individually:

- Task identification uses the vault's TaskNotes settings (`taskIdentificationMethod`, `taskTag`, `tasksFolder`, `excludedFolders`, `defaultTaskStatus`) via the pinned upstream `detectTaskFile` — frontmatter tags **or** body hashtags — plus explicit mdbase task types. Tasks outside `TaskNotes/Tasks` are discovered.
- A note with unparseable frontmatter is skipped (code-only warning `unrelated_malformed_notes_skipped`, source stays complete) only when: tag mode, outside the primary task folder, not a current daily note, ≤2 MiB, raw file contains no `#<tag>`, and the header contains no tag/`task` token, backslash escape, or YAML alias/anchor/tag syntax.
- Otherwise it fails closed with `possible_task_unreadable`; other read errors give `collection_record_unreadable`.

No notes, settings, or services were changed.

## Verification

`nix develop path:/home/daniil/perseverance-ai -c bash dev/check.sh` — exit 0, `Standalone offline verification: PASS`. All smoke scripts, full task-initiation/public (43)/generated gates, 101 Markdown files link-checked.

New real-collector regressions (all pass): unrelated malformed note and template do not block a valid task; frontmatter-tagged and body-tagged tasks outside the primary folder are both discovered; malformed notes carrying a task tag in header, a `#task` body, or a backslash-escaped tag remain incomplete; a malformed current daily note remains incomplete; a malformed note in the primary folder remains incomplete.

## Live read-only probe

```bash
ZONE="$(timedatectl show --property=Timezone --value)"   # Europe/Paris
nix develop path:/home/daniil/perseverance-ai -c env PYTHONPATH=python \
  python3 -m ai_system.declared_intent_cli \
  --vault /home/daniil/Sync/Perseverance.Gu --timezone "$ZONE" --summary
```

Exit 0. `planning_source.complete=true`, `task_count=24` (22 files in the configured task folder; tagged tasks elsewhere are now included), `timeblock_count=0`, `candidate_count=0`, `resolution_status=unresolved`, warning `unrelated_malformed_notes_skipped`. Unresolved means no task is planned for the probe instant — a valid answer, not a failure. No `.mdbase` cache directory was created.

**Phase 1 live-source acceptance: passed.**

## Limits

Property-mode identification fails closed on any malformed note (not used by this vault). Skipping is deliberately conservative; a note mentioning `#task` anywhere still blocks completeness if its frontmatter is unparseable.

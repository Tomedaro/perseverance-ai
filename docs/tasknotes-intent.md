# TaskNotes declared intent — Phase 1

## Purpose and authority

Read existing TaskNotes/mdbase planning into the private Current Situation projection. This is intent resolution, not choosing priorities, writing tasks, rescheduling, or permission to interrupt. No service is started by this interface.

## Explicit use

From the standalone repository:

```bash
nix develop -c env PYTHONPATH=python python3 -m ai_system.declared_intent_cli \
  --vault /absolute/path/to/vault --timezone Europe/Berlin --summary
```

Supply the intended IANA timezone explicitly; Europe/Berlin above is an example, not an inferred user preference. `--as-of EPOCH` fixes the evaluation instant for replay. `--ai-dir /path/to/existing/AI` optionally adds the existing explicit active-session and observation files. Without it, only planning contributes intent.

`--summary` prints counts, status, and warning codes without task labels or note bodies. Omit it only when intentionally inspecting the private projection locally. Source unavailability/incompleteness returns exit 2; a complete but empty or ambiguous source can return exit 0, because source health is not the same as resolved intent.

## Pinned upstream tooling

The development shell provides mdbase-tasknotes **0.2.0-rc.3**, sourced from commit `29f7218fc4adf9c4a5054c40dcb298e908a0deff` and its npm lock. Its dependencies include mdbase **0.3.0-rc.9** and TaskNotes model **0.3.0-rc.21**. Python timezone data is pinned with the development environment.

The upstream `mtn` executable remains available but includes mutating commands; it is not a safe arbitrary-command interface for a model. The application reader never accepts arbitrary CLI verbs or shell expressions.

`mtn list --json` does not expose pagination completeness, and `--on` does not itself expand recurrence. Therefore the pinned package also builds a small `perseverance-tasknotes-read` companion using upstream field mappings, mdbase typed reads, and the TaskNotes calendar/recurrence implementation. This does not add a custom Markdown/YAML/recurrence parser or second task store.

Sources:

- [Official CLI documentation](https://tasknotes.dev/obsidian/mdbase-tasknotes-cli/)
- [Pinned CLI source](https://github.com/callumalpass/mdbase-tasknotes/tree/29f7218fc4adf9c4a5054c40dcb298e908a0deff)
- [Pinned TaskNotes model](https://github.com/callumalpass/tasknotes-model/tree/90ed9666eaebb2f9c371b64ce559f401ea230ef6)
- [TaskNotes 5.0.5](https://github.com/callumalpass/tasknotes/tree/be9a8dd9c18bbd8d80dbce0342828258a6f5432d)

## Enforced read boundary

The Python reader runs the companion with a read-only vault bind and root, hidden home/runtime state, fresh temporary state, and network/PID namespaces. Output/error bytes and runtime are bounded; subprocess stderr is not copied into the projection. An unavailable sandbox is a source failure, never a reason to run unprotected.

The collector skips type-pack recovery and refuses existing interrupted transaction state. A pinned dependency patch, enabled only for the companion, disables persistent cache and propagates swallowed scan/record-read errors. The mount remains the independent no-write boundary. The ordinary mtn executable is not converted into a read-only tool.

No raw task bodies/descriptions are returned. Only bounded selected planning metadata enters normalization. A live probe must use summary output and must not persist personal task labels as fixtures.

## Intent rules

- Unscheduled, due-only, and date-only plans do not establish current-now intent.
- Timed task occurrences need a positive explicit time estimate; renderer-default duration and due-date markers are not work-interval authority. Intervals use exclusive ends and a bounded duration.
- The pinned upstream model owns recurrence and calendar occurrence expansion, including completed/skipped/materialized instances. It does not grant priority or mutation authority.
- Native timeblocks come from daily-note frontmatter, not task time entries. A configured day plus HH:MM start/end supplies the interval; a uniquely linked task supplies identity. Named unlinked blocks remain distinct commitments. Unsupported or ambiguous attachment links fail conservatively.
- Duplicate representations of the same task can resolve as one commitment with provenance. Distinct simultaneous commitments remain ambiguous.
- A fresh explicit session can supersede older plan declarations. Newer/unknown conflicting declarations are not silently discarded; stale/future/invalid sessions do not override fresh plans.
- Floating clocks require the explicit timezone. DST folds/gaps are not silently guessed; offset timestamps are explicit instants. TaskNotes calendar normalization is rechecked against raw civil evidence before use.
- Truncation, malformed data, unsupported metadata, or incomplete reads produce uncertainty, not a unique answer from a prefix.

## Current compatibility limits

The reader verifies tasknotes.task **0.3.0-rc.6** implementation metadata. Other contract versions need compatibility evidence, not silent acceptance.

Native daily-note paths currently use the verified ISO `YYYY-MM-DD` format from `.obsidian/daily-notes.json`, including its configured folder. Missing/unsafe/unsupported naming metadata is an incomplete source. Timeblocks ending at or before their start are not assumed to cross midnight. These limitations are explicit; no vault conversion is attempted to satisfy them.

## Acceptance and next phase

The [Phase 1 contract](../changes/0003-declared-intent/SPEC.md) and [evidence](../changes/0003-declared-intent/EVIDENCE.md) describe executable acceptance. The existing aggregate gate includes synthetic upstream-backed collection reads and interval/session regressions.

Phase 2 ActivityWatch observation is separate. Phase 1 does not activate transport, show Tasker cards, change the kernel database/public message schemas, or claim the full behavioral loop is deployed.

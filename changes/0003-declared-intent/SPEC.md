# Change 0003 — Phase 1: read-only Declared Intent

## Authority / baseline

Approved by the user's instruction to work on the existing foundation Phase 1. Baseline `5d0165cda18a7e23b4e0ca6e8b482cbb03b06df9`. This is not a vault cleanup, deployment, ActivityWatch, Outcome, or model phase.

## Observable end state

A pinned TaskNotes/mdbase reader feeds bounded normalized task/calendar/timeblock evidence into the existing pure Current Situation intent projection. One explicit CLI can read a supplied vault and optional existing AI session state without mutating the vault, caches, recovery journals, schedules, tasks, or application configuration. Missing/malformed/incomplete sources remain uncertain rather than selecting an arbitrary task.

## Verified upstream contract and necessary adaptation

- Actual plugin: TaskNotes 5.0.5; collection spec 0.3.0; task type v5 implements tasknotes.task 0.3.0-rc.6.
- Pin mdbase-tasknotes 0.2.0-rc.3 (git 29f7218fc4adf9c4a5054c40dcb298e908a0deff), not the older npm latest 0.1.3. Its lock pins mdbase 0.3.0-rc.9 and model 0.3.0-rc.21.
- `mtn list --json` omits pagination metadata, and `--on` does not expand recurrence. A small companion collector built with the pinned CLI uses its field-mapping helpers plus upstream mdbase/TaskNotes model APIs, preserving completeness metadata and using upstream calendar/recurrence semantics. No custom Markdown/YAML/recurrence engine.
- mdbase opening can recover transactions and persist caches. The collector skips recovery and rejects existing transaction journals; an explicit narrowly scoped dependency read-only-mode patch disables cache and propagates swallowed I/O/read errors. The caller additionally enforces a read-only mount and network isolation. Ordinary mtn command behavior remains unchanged.
- Native TaskNotes timeblocks are daily-note frontmatter `timeblocks` with id/title/startTime/endTime and optional attachments. Clock strings are HH:MM; daily note supplies the date. Time entries are not plans. Read daily-note frontmatter through mdbase, never a bespoke YAML parser.

## Semantics

- Unscheduled and due-only tasks do not declare current intent. Date-only schedules remain intended-on-day, not now.
- A timed schedule needs a positive explicit timeEstimate to bound it; do not turn renderer-default duration or due date into an asserted work interval. End is exclusive. Reject invalid/excessive intervals.
- Recurrence and materialized occurrence behavior come from pinned upstream model calendar APIs. Completed/skipped/archived entries are not current candidates. Preserve occurrence identity and provenance.
- Native timeblocks carry their own explicit interval. A single unambiguous linked task attachment adopts that identity; unnamed, missing/ambiguous links remain explicit block identity or uncertainty, never an invented task match. Deduplicate simultaneous candidates for the same stable task identity; genuinely different overlapping commitments are ambiguous.
- Require an explicit IANA timezone. Offset datetimes are instants. Floating local dates/times are interpreted in that zone; reject nonexistent/ambiguous local clocks rather than silently choosing a DST fold/gap correction. No automatic rescheduling.
- A fresh explicit active session may override an older planned declaration; a newer conflicting declaration or uncertain session does not silently disappear. Stale/invalid/future sessions cannot override fresh plans. Preserve provenance/warnings and deterministic same-input/as-of/policy results.
- Bounds apply to record counts, stdout/stderr, duration, and runtime. Query truncation or malformed task/timeblock/calendar data makes schedule evidence incomplete; no unique-plan resolution from an arbitrary prefix. Fresh explicit session can remain independently useful when source reading fails.

## Private collector interface

A private JSON object: source version; complete boolean; warnings; selected task metadata; upstream calendar entries; native timeblocks with day/path. No note bodies, descriptions, credentials, or unbounded raw context. It is not a new public transport schema. Caller passes explicit vault, as-of, timezone, record bound, and known daily-note paths; no arbitrary CLI verbs/where expressions/model commands.

## Scope

- `nix/` pinned tool package/read-safety patch; `integrations/tasknotes/` companion collector and metadata-only/synthetic fixture resources.
- New bounded Python adapter/CLI and deterministic interval normalizer; existing `current_situation.py` integration and affected contract tests.
- Extend the pinned dev environment, aggregate sandbox environment, and existing test inventory to exercise Phase 1.
- Root current state/roadmap/development and scoped evidence. Preserve foundation originals and historical evidence.
- No kernel DB/public transport schema change, real Stuck publication, task writes, plugin migration/config changes, model/network provider calls, phone actions, or live services.

## Acceptance

1. Tool pin/build/version and real synthetic collection reads prove actual output shapes, recurrence, native daily timeblocks, and field mappings.
2. Deterministic tests cover unscheduled/date-only/due-only, bounded timed tasks, linked/unlinked blocks, overlaps, same-task deduplication, fresh/stale/session conflict, timezone/DST, malformed/missing/oversized/incomplete sources, safe errors, and no writes.
3. Real collector runs in a read-only/no-network sandbox on a synthetic collection during the complete offline gate; no fixtures pretending to be executable integration.
4. One live read-only probe on the explicitly known vault emits only sanitized counts/status/warning codes to evidence, not personal labels/task bodies. Source is enforced read-only; no mutable copies or persistent raw stdout.
5. Run targeted Phase 1 and the complete existing isolated offline gate once after integration, resolve failures without weakening contracts, record exact results and limits, then selectively commit.

## Failure / rollback / stop

Upstream incompatibility must produce an explicit blocked/unknown source, not silent conversion or guessed fixtures. Do not change user data to make the reader work. An unsupported external interface that cannot be resolved safely is reported as a genuine blocker. Stop after this Phase 1 unit; no automatic next phase. Rollback reverts the isolated source/tooling change; no data migration is required.

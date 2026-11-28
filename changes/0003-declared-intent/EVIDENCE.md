# Change 0003 — Phase 1 declared intent evidence

## Baseline and scope

Baseline `5d0165cda18a7e23b4e0ca6e8b482cbb03b06df9`. The user approved Phase 1 from the adopted foundation roadmap, not a new vault audit or deployment phase.

Scope: pinned mtn/mdbase/model reader, bounded read-only process adapter, pure interval/session reconciliation, synthetic fixtures, tests, environment integration, and documentation. No TaskNotes/configuration migration, task writes, model/phone requests, live queue processing, ActivityWatch installation, or service activation.

## Current source metadata

Read selected local plugin/settings/schema metadata only:

- TaskNotes manifest **5.0.5**; configured tasks folder `TaskNotes/Tasks`; mdbase enabled, API/MCP disabled.
- Collection spec **0.3.0**, task type version **5**, implements tasknotes.task **0.3.0-rc.6**.
- Native daily-note configuration: ISO `YYYY-MM-DD` filenames and an existing configured folder.
- No transaction recovery roots were present at the metadata observation.

This is not an all-record migration audit. Any live execution below is constrained to a read-only/no-network sandbox and sanitized summary output.

## Upstream pin and design evidence

- mdbase-tasknotes **0.2.0-rc.3**, source commit `29f7218fc4adf9c4a5054c40dcb298e908a0deff`.
- Source hash `sha256-0NZ6poqIfzjyj5sEP8ew6KmrFzVsKKp5znnCRZC6WVw=`; npm dependency hash `sha256-RrMrMhdRF82K4FoVWM9Ijf0Uw9bKqVe8UMzAfcew9tw=`.
- Upstream npm lock includes mdbase **0.3.0-rc.9** and model **0.3.0-rc.21**; ordinary npm latest is older and was not selected.
- The CLI's JSON list omits pagination metadata; `--on` filters instance state but is not an occurrence expander. The companion uses the same upstream mapping plus canonical query/model calendar APIs rather than reimplementing parsing/recurrence.
- mdbase can recover transactions and persist caches, and its query/scanner paths can suppress read errors. The narrowly scoped companion-only dependency patch disables cache and surfaces scan/canonical-query read errors. The collector skips recovery/rejects journal state, and an independent read-only mount enforces no source writes.
- TaskNotes native timeblocks are daily-note frontmatter (`id`, `title`, `startTime`, `endTime`, optional `attachments`), not `timeEntries`. Date/time interpretation uses explicit daily-note date and IANA zone.

## Build and targeted acceptance

`nix build path:/home/daniil/perseverance-ai#mtn --no-link --print-out-paths` successfully built the pinned package. The development shell subsequently realized the revised collector and printed `mtn --version` as **0.2.0-rc.3**.

Initial pure semantic tests passed. Real reader tests exposed a sandbox mountpoint creation failure under the read-only root; corrected the mount to an isolated `/tmp/collection` destination. A later synthetic collection-open failure exposed missing fixture data-contract registry metadata. These failures were not classified as passes or bypassed.

## Complete isolated acceptance

Executed:

```bash
nix develop path:/home/daniil/perseverance-ai -c bash dev/check.sh
```

Exit **0**, ending `Standalone offline verification: PASS`.

- **121** project Python sources compiled without source-tree bytecode writes.
- All **37** broad smoke scripts passed: the original 35 plus pure TaskNotes normalization and real-reader suites.
- Current Situation: **26** scenario tests, including session/plan conflicts and provenance-preserving deduplication.
- TaskNotes normalization: **5** grouped scenario tests, including date/due non-intent, intervals, overlaps, bounds, DST folds/gaps/offsets, and malformed/incomplete inputs.
- Actual pinned collector: **10** end-to-end regression functions passed, including read-only task resolution, linked/unlinked native blocks, recurrence expansion/completed-instance suppression, malformed/truncated source refusal, invalid cache isolation, recovery-journal refusal, time/output limits, and summary redaction/exit codes.
- Existing full task-initiation/public/generated gates passed: kernel **575**, acceptance **146**, integrity **83** checks; **43** public pytest cases and the configured Hypothesis suite.
- Documentation links checked **100** Markdown files; doc/patch/whitespace gates passed. The existing nonfatal SQLite `autocommit` drift warning was not suppressed.

The final error classifier and pinned timezone environment receive a targeted follow-up check recorded below; no existing behavioral coverage was removed to obtain this result.

## Live source probe — fail-safe behavior, not operational acceptance

The explicit timezone was read from system metadata as **Europe/Paris**, not inferred from task text.

```bash
ZONE="$(timedatectl show --property=Timezone --value)"
nix develop path:/home/daniil/perseverance-ai -c env \
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=python PYTHONTZPATH= \
  python3 -m ai_system.declared_intent_cli \
  --vault /home/daniil/Sync/Perseverance.Gu --timezone "$ZONE" --summary
```

The read-only probe returned exit **2**, with `resolution_status=unresolved`, `freshness=unknown`, `planning_source.complete=false`, and warning codes `collection_record_unreadable`, `tasknotes_incomplete`. This is deliberately not interpreted as an empty/no-plan vault.

A temporary in-memory diagnostic used the same read-only/no-network mount and cache-disabled upstream collection. It emitted only scanner/error-code counts, never paths, task labels, messages, frontmatter, or note bodies. The upstream canonical scanner found **957** records; **5** returned `invalid_frontmatter`, all outside the configured task-folder path. Malformed frontmatter prevents proving that a record has no task declaration, so these records cannot safely be skipped.

An earlier independent directory diagnostic also included 5 protected metadata resources and reported file-not-found for those; this was not the authoritative scan and is not a production-reader bug. The canonical scanner excludes those resources correctly; the confirmed remaining source blocker is the 5 rejected frontmatter records.

**Phase 1 implementation/offline acceptance is complete, but live-source acceptance remains blocked.** No personal note was edited, silently excluded, or converted to get a pass. Finishing the live gate requires a bounded review/proposed repair of those specific records, not a vault-wide reorganization or permission to advance to Phase 2.

## Final targeted verification

Executed the final targeted command:

```bash
nix develop path:/home/daniil/perseverance-ai -c bash -c \
  'set -euo pipefail; export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/python:$PWD/tests"; python3 tests/tasknotes_intent_smoke.py; python3 tests/tasknotes_reader_smoke.py; bash dev/llm/check-ai-docs.sh'
```

Exit **0**: all 5 grouped pure semantic tests and all 10 actual-reader regression functions passed, including the explicit privacy-preserving unreadable-source warning code. The developer shell forces the pinned Python timezone database rather than depending on a host database. Documentation checked 100 Markdown files and passed; the existing nonfatal SQLite warning remains.

## Limits and rollback

The reader deliberately fails conservatively for unsupported contracts/daily-note naming, incomplete reads, oversized sources, ambiguous/nonexistent floating DST clocks, and unsupported cross-midnight native blocks. It does not mutate a vault to achieve compatibility.

Rollback is source/package selection only; no personal-state migration is part of this unit. Existing kernel transport/public schemas remain unchanged. Only the currently exercised architecture receives execution evidence; no Android, physical-phone, live notification, or ActivityWatch acceptance is implied.

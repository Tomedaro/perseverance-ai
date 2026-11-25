# Change 0001 — Standalone Re-baseline

## Status

Prepared next unit, not yet executed. Run after foundation adoption and explicit approval.

This adapts the supplied foundation spec to known extraction/tooling facts; it does not authorize portability repairs.

## Objective

Establish an evidence-backed description of the **actual current standalone repository and live integration environment** after the months-long pause and upstream TaskNotes/ActivityWatch changes.

No product behavior changes.

## Desired end state

The repository contains an updated `CURRENT_STATE.md` (or a proposed replacement if the old format is unsuitable) that answers, with command/file evidence:

- standalone repository HEAD, branch and clean/dirty state;
- test/dev entry points, which tests actually pass standalone if safely runnable, and explicit structural blockers otherwise;
- any remaining assumptions that require the NixOS monorepo;
- TaskNotes/Obsidian current versions and mdbase schema/files;
- representative read-only `mtn` output shapes needed for the next adapter slice;
- ActivityWatch installed version, distribution, server, watchers and bucket inventory;
- whether browser tracking is active;
- whether Android ActivityWatch exists/is configured;
- Tasker operational project/version and current explicit-action queues;
- Syncthing paths relevant to Perseverance;
- currently active Perseverance-related systemd/user services;
- which legacy observation components are live (`coach-daemon`, passive phone bridge, etc.);
- discrepancies between repository documentation and reality.

## Hard constraints

- Read-only against user planning/activity data.
- No service enable/disable.
- No package upgrades.
- No TaskNotes migration.
- No ActivityWatch installation.
- No NixOS rebuild/switch.
- No Tasker modification.
- No schema/public-contract change.
- No cleanup/deletion.
- Do not upload raw ActivityWatch history, TaskNotes bodies, secrets or OAuth/API configuration.

## Repository scope

Expected writes:
- `CURRENT_STATE.md` or an explicitly agreed replacement;
- `changes/0001-rebaseline/EVIDENCE.md`;
- at most a small fixture/sanitized-shape file if required to record external interfaces.

No production Python/Nix/Tasker code changes.

## Read-only evidence to collect

### Git / tests

- `git status --short`
- `git log -1 --oneline`
- repository file map
- discover canonical smoke/full tests
- inspect runner safety/path assumptions first; run only tests that do not mutate the live environment and can run without structural repairs
- known monorepo-path blockers are inventory findings, not permission to rewrite tests or narrow their inventory

### TaskNotes / Obsidian

Record versions and sanitized metadata only.

The user reported updating TaskNotes; its manifest was observed at 5.0.5 during extraction. Recheck metadata rather than assuming that a version string proves vault conversion, enabled state, or mdbase/mtn compatibility. Do not rerun or trigger migration.

Verify:
- mdbase config/type files;
- TaskNotes task folder;
- scheduled/due/timeblock field shapes;
- `mtn` availability/version if already installed.

If `mtn` is not installed, record that fact. Do not install during this change.

### ActivityWatch

Record:
- installed version(s);
- current process/distribution;
- available watcher/bucket names and metadata;
- canonical-query capability;
- browser watcher presence.

Do not export event contents wholesale.

### Phone/transport

Record:
- Tasker project version if available from existing artifact/state;
- queue paths/state;
- Syncthing root;
- Android ActivityWatch presence only if it can be checked without changing configuration.

## Acceptance criteria

1. No live behavior changed.
2. Repository remains clean except approved documentation/evidence writes.
3. `CURRENT_STATE.md` clearly distinguishes:
   - verified current fact;
   - last-known fact not reverified;
   - target architecture;
   - unresolved question.
4. Every next-phase dependency has a concrete current-state answer or is marked unresolved.
5. Each proposed implementation slice either has concrete interface evidence or is explicitly gated on a named unresolved prerequisite. Do not invent data formats to declare readiness.
6. Inventory can finish with explicit blockers; operational standalone readiness remains unproven until the relevant tests and integrations actually pass.

## Stop conditions

Stop the affected probe if:
- tests need structural portability changes;
- an external data shape needs unavailable credentials, mutation, or unsafe disclosure;
- live state requires a different implementation/deployment phase.

Record the blocker and continue only independent safe metadata inventory. Do not repair it, install tools, migrate data, or substitute narrowed tests in this unit. If extraction identity is invalid or source ownership is unclear, stop the entire unit. A later portability/implementation change requires its own approved spec.

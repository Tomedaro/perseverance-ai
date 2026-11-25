# Change 0002 — Standalone development and verification portability

## Authority and baseline

Approved by the user's instruction to proceed after read-only re-baseline.
Baseline: `6300fb48d1e7a04e2f0c206ccc11c3c9c6a792a7` on `refactor/task-initiation-boundaries`.

## Problem and observable end state

The independent repository retains monorepo-root assumptions in tests, development scripts, and documentation. Provide one pinned command to run the complete applicable offline verification inventory without the NixOS checkout, personal vault, user-global Python modules, network, or clipboard access.

## Scope

- New repository-owned `flake.nix` and generated `flake.lock`, plus `dev/check.sh` as the aggregate offline gate.
- Retarget existing broad, task-initiation fast/full, public acceptance, documentation, packaging, audit, and explicit diagnostic/developer wrappers to standalone paths and the selected environment Python.
- Migrate affected test root/path assumptions; preserve existing behavioral scenarios, public acceptance manifest coverage, and generated state-machine coverage. Remove incidental wording/source-text assertions rather than replacing them with new wording pins; do not remove meaningful authority/contract checks.
- Retire obsolete `dev/rebuild-default.sh` and its active callers/instructions. Host deployment belongs to the separate NixOS consumer.
- Update active development/operations/agent/current-state/roadmap documentation and scoped evidence. Foundation originals and historical evidence remain unchanged.
- No product Python/Nix module/Tasker protocol changes. If a runtime bug is exposed, report it and revise this contract before changing production behavior; do not suppress the failing check.

## Environment and boundaries

Pin nixpkgs to revision `f9a75f41be3a74eab55d3a7679d34ad6cc0da977`, recording its lock hash. Provide Python with pytest/Hypothesis, Bash, Git, core Unix tooling, and bubblewrap for aggregate acceptance isolation.

Preserve the 35 broad smoke scripts, task-initiation fast/full tests, public quality/manifest gate, generated state-machine checks, and applicable documentation checks. Avoid duplicate new test conventions: retain existing runners and fast/full semantics. Compile/cache output belongs in temporary state; test runners never copy logs to the desktop clipboard or fetch floating Nix packages.

The aggregate gate should hide the actual personal home, expose only this repository read-only, isolate temporary/XDG state and runtime sockets, and disable external networking. No service starts/stops, package activation, model requests, vault writes, queue processing, device interaction, dependency/vault migration, or NixOS rebuild/switch.

Diagnostics remain explicit operator tools, not offline acceptance. Retarget their paths/environment but do not invoke them against live data for this unit.

## Acceptance

1. `nix develop -c bash dev/check.sh` runs all applicable offline tiers from this repository using the locked environment.
2. The gate works without access to either original NixOS checkout or user data and cannot write to source or desktop state.
3. Preserve all consumer-visible contract coverage. No special-case bypasses, fake fallbacks, narrowed manifests, symlink replicas of the monorepo, or mandatory user-global packages.
4. Portable doc/link/patch checks cover the actual standalone tree; historical docs are marked as history rather than treated as current implementation claims.
5. Evidence records exact commands/results, actual environment versions, full inventory results, limitations, and rollback. Commit only this unit's changes using the selective commit namespace.

## Failure and rollback

If namespace isolation is unavailable, report the concrete platform failure and use only an explicitly equivalent safe validation boundary; do not claim sandbox acceptance. Failures must remain failures. Source rollback is a normal isolated commit revert; no user-state migration should have occurred.

## Stop

Stop after the standalone baseline is verified and committed. Do not install mtn/ActivityWatch, implement adapters or Outcome, or deploy product services automatically.

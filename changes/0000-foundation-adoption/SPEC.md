# Change 0000 — Foundation documentation adoption

## Status and authority

Approved by the user's instruction to proceed after exact history extraction.
This is the documentation-adoption unit only; no automatic continuation into re-baselining, portability, or deployment.

## Problem

The exact extracted checkpoint retains monorepo ownership instructions and an older model-before-Outcome roadmap. Copying the foundation alone would leave competing authorities.

## Observable end state

- The verified 2026-11-25 foundation pack is installed at `docs/foundation/`, using its numbered filenames.
- Root orientation, agent instructions, development/operations guidance, and roadmap agree on standalone ownership and Outcome-before-model sequencing.
- ADR 0009 records precedence and partial supersession of ADR 0008 without rewriting runtime contracts or historical evidence.
- `CURRENT_STATE.md` separates verified extraction observations, unverified dependencies, target design, and the inherited August snapshot.
- The MIT license notice is retained and local runtime/cache artifacts are ignored.
- The next read-only unit has a bounded `changes/0001-rebaseline/SPEC.md`.

## Inputs and outputs

Input: clean extracted checkpoint `20bde47210fe7438fd06760e618bc8c8055d5142`; source checkpoint `89e07a5f051325ab24b1b60444a5351d3f229ef5`; foundation archive SHA-256 `5056360ea0b7fe019912683efd2655e9b56904c390e65abf4aa5f2f4d01f1f64`.

Output: a documentation-only commit plus LICENSE and `.gitignore`; no product source changes.

## Scope

- New: `docs/foundation/*`, `docs/adr/0009-standalone-foundation.md`, `changes/0000-foundation-adoption/*`, `changes/0001-rebaseline/SPEC.md`, `LICENSE`, `.gitignore`.
- Existing: `README.md`, `AGENTS.md`, `ROADMAP.md`, `DEVELOPMENT.md`, `OPERATIONS.md`, `CURRENT_STATE.md`, `ARCHITECTURE.md`, `docs/adr/0008-laptop-task-initiation-kernel.md`, `workflow/CHATGPT_WORKFLOW.md`.

## Invariants and non-goals

No Python/Nix/Tasker/test/script changes, dependency installs/upgrades, source-directory renames, service operations, NixOS builds/switches, live queue processing, vault writes, schema changes, model calls, or publishing. Preserve original foundation document bytes. Historical implementation and verification claims remain explicitly historical, not rerun certifications.

## Verification

Use a throwaway read-only script to check the supplied archive checksums, installed foundation identity, local Markdown link targets in the changed/new documents, required precedence/state distinctions, allowed changed-path scope, and whitespace. The inherited documentation scripts hard-code `modules/programs/ai`; do not run them or rewrite them within this unit. Record their portability limitation rather than implying they passed.

## Failure and rollback

Do not overwrite unexpected user changes. Report conflicting facts or a checksum mismatch. Roll back this unit by reverting its isolated documentation commit; no mutable user state migration is involved.

## Acceptance

One canonical product/development direction; all scoped documentation checks pass; an evidence record names the exact checks and limitations; selective commit includes only this unit's changes. No claim of complete standalone testing or deployment.

# AGENTS.md

Perseverance AI is a local-first assistive execution system: help turn user-chosen intentions into real action with minimum intervention burden.

## Read first

1. [Product charter](docs/foundation/00_PRODUCT_CHARTER.md)
2. [Target architecture](docs/foundation/02_TARGET_ARCHITECTURE.md)
3. [Current state](CURRENT_STATE.md) and [roadmap](ROADMAP.md)
4. [Foundation adoption ADR](docs/adr/0009-standalone-foundation.md)
5. The approved `changes/<id>/SPEC.md` and relevant source/tests

## Ownership and authority

- This standalone repository owns product development; NixOS is a future pinned deployment consumer.
- Task/planning state: TaskNotes/mdbase; ambient activity: ActivityWatch; explicit phone interaction: Tasker; transport: Syncthing.
- Perseverance owns short-timescale session state and deterministic reconciliation, lifecycle, persistence, and capability enforcement.
- Models propose; they do not own goals, state transitions, or mutation authority.
- Foundation decisions supersede conflicting inherited design/workflow instructions. See ADR 0009 for historical-document status.

## Invariants

- Observation is not interpretation; due/date-only scheduling is not current-now intent.
- Preserve uncertainty and ambiguity; mismatch does not grant permission to interrupt.
- Aligned work defaults to silence; explicit Stuck is a request for help.
- A Start click is not a successful outcome.
- No silent task/goal/schedule mutation or automatic raw-telemetry disclosure to models.
- Outcome evidence and a deterministic real-use trial precede model shadow mode and conditional visible assistance.

## Work discipline

- Orient read-only, then work only within one approved change spec.
- Preserve unexpected user changes. Keep diffs behavior-sized; no drive-by frameworks or refactors.
- Verify the actual changed surface with scoped checks and record exact results/limitations in `changes/<id>/EVIDENCE.md`.
- Run `nix develop -c bash dev/check.sh` for the complete isolated offline gate; see [development](DEVELOPMENT.md) for targeted tiers and namespace/tool requirements. Never weaken coverage or silently bypass isolation.
- Use the selective commit tool when available; never include unrelated work.
- Stop after the approved unit. Do not start the next roadmap phase automatically.

If reality contradicts the spec, report the mismatch; do not repair a different phase opportunistically.

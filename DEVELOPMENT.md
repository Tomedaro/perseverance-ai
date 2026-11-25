# Development guide

## Ownership and reading order

Develop product code in this standalone repository, not the embedded NixOS copies.
Read [AGENTS.md](AGENTS.md), the [charter](docs/foundation/00_PRODUCT_CHARTER.md), [target architecture](docs/foundation/02_TARGET_ARCHITECTURE.md), [current state](CURRENT_STATE.md), [roadmap](ROADMAP.md), and the approved `changes/<id>/SPEC.md`.

[ADR 0009](docs/adr/0009-standalone-foundation.md) defines precedence. Inherited workflows, broad extension proposals, and ADR 0008's older sequencing do not authorize work outside the active spec.

## One unit at a time

1. Orient read-only: repository identity, current work, exact source/tests, relevant contracts, and unresolved assumptions.
2. Record observable end state, file scope, invariants, failure behavior, acceptance, and rollback in the change spec.
3. Implement the smallest coherent diff. Preserve user work; no drive-by dependency/framework additions.
4. Verify the changed behavior and adjacent consumer-visible risks using isolated inputs.
5. Record exact commands, outcomes, limitations, and the next safe unit in `changes/<id>/EVIDENCE.md`.
6. Commit only the unit's changes, using selective commit tooling when available. Stop for review.

## Verification availability during migration

The extracted `dev/run-smoke.sh`, `dev/run-task-initiation-tests.sh`, and `dev/llm/` checks still assume the former `modules/programs/ai` monorepo location. Their presence is not proof that they work from the standalone root.
There is no repository-owned standalone dev environment yet. Historical full task-initiation checks require Python, pytest, and Hypothesis.

Do not run `dev/rebuild-default.sh` here: it targets an old host workflow, not standalone product verification.
Do not use a live diagnostic, queue processor, model call, or NixOS rebuild as an offline test.

For documentation adoption, change 0000 uses a throwaway read-only verification script checking foundation byte identity, scoped local Markdown links, whitespace, documentation precedence, and the allowed file boundary. Its exact command and results belong in [change 0000 evidence](changes/0000-foundation-adoption/EVIDENCE.md).
This does not certify the inherited documentation runners or product test suites.

For later behavior changes, first make verification portable under a separate spec. Preserve the existing offline smoke/full/public acceptance/state-machine inventory; do not omit failing paths merely to get green. Document the actual standalone commands once implemented rather than inventing working commands now.

## Runtime and protocol boundaries

- Models propose; ordinary code owns state, persistence, authority, and effects.
- No silent TaskNotes/goal/schedule mutation or unauthorized live action.
- TaskNotes is planning authority, not a model execution backend.
- Current Situation and Outcome are deterministic projections; uncertainty is represented.
- Observation, intent resolution, receptivity, and action selection remain separate.
- Any public contract change requires explicit scope and migration of every producer/consumer.
- No live user data, credentials, raw activity exports, or personal task bodies in evidence fixtures.

See [SAFETY_MODEL.md](SAFETY_MODEL.md), [PROTOCOLS.md](PROTOCOLS.md), and [schema registry](docs/SCHEMA_REGISTRY.md) for inherited implementation contracts; the foundation sets future direction without pretending existing behavior has changed.

## Documentation roles

- `README.md`: orientation and current usability limits.
- `docs/foundation/`: accepted stable product/design baseline.
- `docs/adr/`: accepted decisions and explicit supersession.
- `CURRENT_STATE.md`: verified current facts, historical facts, targets, and unknowns kept distinct.
- `ROADMAP.md`: phase order and gates, not implementation claims.
- `changes/<id>/SPEC.md`: one approved work contract.
- `changes/<id>/EVIDENCE.md`: observed proof and limitations.

Preserve historical evidence as historical. Do not duplicate one changing fact into every design document.

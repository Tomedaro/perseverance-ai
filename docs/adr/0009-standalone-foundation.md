# ADR 0009 — Standalone product ownership and foundation reset

## Status

Accepted, 2026-11-25, through the approved migration plan and foundation-adoption unit.
Partially supersedes [ADR 0008](0008-laptop-task-initiation-kernel.md); no runtime/public-contract change.

## Context

The exact history extraction preserved the August Current Situation checkpoint, transport implementation, older roadmap, and monorepo tooling. The November foundation changes development ownership and product sequencing. Merely adding documents would leave competing instructions and misleading current-state claims.

## Decision

1. This standalone repository owns new product development. NixOS becomes a separately verified pinned deployment consumer; do not develop both embedded copies in parallel.
2. Adopt the numbered [foundation documents](../foundation) unchanged as the stable product/design baseline. The [charter](../foundation/00_PRODUCT_CHARTER.md), [target architecture](../foundation/02_TARGET_ARCHITECTURE.md), and [decision register](../foundation/09_FROZEN_DECISIONS_AND_OPEN_QUESTIONS.md) define target constraints, not deployed capabilities.
3. TaskNotes/mdbase owns planning; ActivityWatch is the preferred ambient observation owner; Tasker is the explicit phone edge; Syncthing transports files. Exact versions, interfaces, and deployment remain subject to read-only re-baselining.
4. Current Situation remains deterministic, recomputable, uncertainty-aware, and separate from receptivity/intervention policy. Existing code is not retroactively claimed to satisfy every target boundary.
5. Outcome evidence and a deterministic closed loop/trial precede model shadow mode. Visible model proposals require subsequent evidence. A remote provider is not a prerequisite for the first useful deterministic loop.
6. A Start click or Card Receipt is interaction/transport evidence, not an observed start or sustained progress. Existing validators, schemas, queues, and state paths remain unchanged.
7. Preserve deterministic lifecycle/authority, Tasker contracts, conservative replay, proposal-only models, data minimization, and explicit durable-mutation gates from earlier decisions.

## Documentation precedence

- Foundation and later explicit superseding ADRs govern target design.
- Approved change specs bound implementation authority; they cannot silently contradict foundation decisions.
- Code/tests establish implementation behavior; CURRENT_STATE distinguishes current observations, historical evidence, targets, and unknowns.
- ROADMAP is the one active sequence. ADR 0008's model-before-Outcome order and Start-button start-rate proxy are historical, not active policy.
- ARCHITECTURE, PHILOSOPHY, EXTENSION_MODEL, and workflow files retain earlier context where useful; they do not authorize frameworks, broader scope, or mandatory web-chat routing.
- Opening an old file does not reinstate its superseded instructions. Follow the root AGENTS and current approved spec.

Reopen a frozen decision only for an actual upstream change, contradictory real-use evidence, invariant failure, demonstrated simplification, or privacy/security necessity—not merely a new idea.

## Consequences

Preserve the exact extraction checkpoint and history. Foundation adoption is separate from test portability, dependency upgrades, vault migration, packaging, activation, and old-copy removal. The next unit is [read-only re-baseline](../../changes/0001-rebaseline/SPEC.md), not adapter implementation or deployment.

The inherited monorepo test/doc runners are known portability work; retain their behavioral coverage rather than suppressing failures. Keep private recovery bundles and personal data out of published evidence. The upstream MIT notice is retained in the standalone LICENSE.

## Rollback

Revert this isolated documentation-adoption commit to restore the extracted documentation baseline. No user-data or runtime migration occurs in this unit. Future deployment rollback needs its own state-compatibility proof.

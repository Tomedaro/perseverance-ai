# Local-first AI goal-achievement companion

This directory contains the AI subsystem for a local-first, inspectable, recovery-oriented goal-achievement companion.

The system is intentionally not a broad autonomous agent. It is a set of local protocols, bridges, planners, review surfaces, and safe action gates that help the user reflect, recover, plan, and act while preserving control.

## Start here

Read these documents in order:

1. `CURRENT_STATE.md` - what is implemented now, what is planned, and what is legacy/direct.
2. `SAFETY_MODEL.md` - authority boundaries, side-effect rules, TaskNotes rules, and LLM boundaries.
3. `PROTOCOLS.md` - exact AI vault queue, state, event, and draft paths.
4. `MODULES.md` - module responsibilities, side effects, and review status.
5. `ARCHITECTURE.md` - conceptual architecture and runtime views.
6. `OPERATIONS.md` - safe diagnostics, smoke tests, and runbooks.
7. `DEVELOPMENT.md` - contribution rules and change process.
8. `ROADMAP.md` - planned work in safety/dependency order.
9. `GLOSSARY.md` - canonical terms.

Audit detail and design review material live under `docs/`.

## Core philosophy

- Local-first: the AI vault is local state and protocol, not a cloud command center.
- Inspectable: important proposals, decisions, events, and state should be files a human can inspect.
- Recovery-oriented: the assistant should help the user recover without shame, pressure, or hidden escalation.
- Agentic but gated: planning can be smart, but durable mutation requires explicit authority and review.
- TaskNotes as commitments: TaskNotes is the durable human commitment surface, not an LLM execution backend.
- LLMs propose: LLM-facing paths may read, classify, summarize, propose, and draft. They must not silently create, edit, archive, delete, launch, or execute.

## Canonical operating model

The companion should maintain distinct user-declared planning state and observed evidence, then reconcile them conservatively:

```text
DECLARED INTENT
Obsidian / TaskNotes / explicit session
schedule, current plan, projects, goals, commitments
             |
             v
     deterministic intent projection
             |
             +------------------------------+
             |                              |
             v                              v
      CURRENT INTENT                 OBSERVED ACTIVITY
                                     Tasker phone telemetry
                                     ActivityWatch / AFK
                                     Anki/app/session evidence
                                     browser evidence when available
             |                              |
             +--------------+---------------+
                            v
                    CURRENT SITUATION
          intent / observation / relation / availability
                            |
                    deterministic policy
                       /           \
                  silence        help candidate
                                    |
                             bounded model reasoning
                                    |
                               intervention
                                    |
                            later observations
                                    |
                                  outcome
```

Obsidian and other user-owned planning surfaces say what the user has already decided or scheduled. Telemetry says what appears to be happening. Neither silently overwrites the other. When they align, the normal behavior is silence. A mismatch is evidence for possible assistance, not proof of failure or permission to nag.

**Intent resolution is not task selection.** Deterministically resolving a current scheduled/planned item that the user already declared is part of understanding the present situation. Choosing what the user ought to do, reprioritizing the day, or overriding an explicit plan is a separate later capability.

`Current Situation` is a bounded, recomputable projection, not a new source of truth: user-owned plans and factual observation records remain authoritative at their own boundaries. The model never receives raw monitoring access or authority to browse the vault. Ordinary code derives the minimal model-facing context needed for one proposal-side judgment.

## Main surfaces

| Surface | Role |
| --- | --- |
| AI vault | Protocol, queue, state, event, draft, and evidence layer. |
| Obsidian | Human review and interaction surface. |
| TaskNotes | Durable human commitment surface. |
| Phone/dialog surfaces | Lightweight interaction and notification surfaces. |
| Action bridge | Gated executor for intentional live actions. |
| Context/planner modules | Read, summarize, propose, and draft. |

## Current caution

Direct TaskNotes mutation paths are removed or disabled:

- `action-bridge promote_task_proposal` is disabled;
- `anki-bridge taskNoteMode = "direct"` is no longer a supported Nix option, and raw `TASKNOTE_MODE=direct` falls back to `propose`.

Do not add new direct TaskNotes mutation. Reviewed drafts and deterministic dry-run validation exist; the real atomic apply/promote writer does not.

## Current architecture transition

The repository contains a strong set of distributed kernel components, but no implemented canonical runtime orchestrator yet. ADR 0008 now fixes the first target: a laptop-side deterministic kernel, triggered through Tasker, for helping the user begin a user-declared task that is explicit or deterministically resolvable from fresh planning state. It uses one API provider behind a narrow adapter, allowlisted context, bounded queues, and outcome evaluation. The current Ollama planner remains implemented legacy/specialist code rather than the canonical future kernel.

## Documentation transition

This documentation set intentionally replaces earlier sprawling README/TODO material with canonical surfaces:

- current truth in `CURRENT_STATE.md`;
- planned work in `ROADMAP.md`;
- concrete refactors in `docs/REFACTOR_BACKLOG.md`;
- protocol truth in `PROTOCOLS.md`;
- safety truth in `SAFETY_MODEL.md`.

Old TODO-style documents were removed to avoid stale instructions overriding code and tests.

## Extending the system

For adding new functionality, read [EXTENSION_MODEL.md](./EXTENSION_MODEL.md). It defines instruments, capability modules, manifests, and modularity rules for future goal-achievement features.

## Project philosophy

Start with [PHILOSOPHY.md](./PHILOSOPHY.md) for the project idea: local-first goal achievement, useful memory, bounded agency, modular instruments, inspectable smartness, efficient progress, recovery-oriented coaching, and human-owned commitments.

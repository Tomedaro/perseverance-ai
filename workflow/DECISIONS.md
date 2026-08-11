# Decisions

## 2026-05-18 - Keep LLM workflow files inside the AI module

Status: accepted

Decision:
Keep project-specific LLM workflow files under `modules/programs/ai`.

Why:
The repository is a NixOS/dotfiles repo, while the AI companion project is only one module inside it. Root-level workflow files would imply that the LLM workflow applies to the whole repo.

Consequences:
- `AGENTS.md` lives at `modules/programs/ai/AGENTS.md`.
- Workflow memory lives under `modules/programs/ai/workflow/`.
- LLM helper scripts live under `modules/programs/ai/dev/llm/`.
- ChatGPT bundles are generated under `modules/programs/ai/chatgpt-bundles/`.

## 2026-05-18 - Use a minimal four-chat workflow

Status: accepted

Decision:
Use four recurring ChatGPT chats:
- `00 Research and Design`
- `01 Implementation`
- `02 Verification and Debugging`
- `03 Release and Retrospective`

Why:
Eight chat types are too much process for a solo developer at day one. Four chats preserve the important boundaries without creating workflow drag.

Consequences:
- Research and architecture share one chat.
- Patch planning and patch creation share one chat.
- Verification and debugging share one chat.
- Final review, handoff, and retrospective share one chat.

## 2026-05-18 - Keep LLMs proposal-side

Status: accepted

Decision:
LLMs may plan, draft, review, and debug, but local checks and human review decide whether work is accepted.

Why:
This matches the project architecture: local-first, inspectable, bounded, and recovery-oriented.

Consequences:
- No patch is considered done until it is applied locally and verified.
- The LLM must not claim implementation success without local evidence.
- Local scripts are the judge for repeatable checks.

## 2026-07-22 - Use a laptop-first task-initiation kernel

Status: accepted

Decision:
Implement the first complete product loop as a Tasker-triggered intervention for an already-known task that the user cannot begin. A deterministic laptop-side kernel owns lifecycle, state, queueing, context selection, validation, and outcomes. One remote API provider supplies bounded proposal-side reasoning behind a narrow adapter.

Why:
Task initiation is a narrower and more testable problem than general prioritization. Laptop-first operation fits the available hardware and current setup. Deterministic ownership preserves the repository's proposal-only, inspectable, and gated architecture.

Consequences:
- Tasker is the first required interface.
- Remote context starts allowlisted; the model does not browse the whole vault.
- Offline/unavailable work is queued with expiry and idempotency.
- Durable task/note/calendar/external mutations still require approval.
- Real TaskNotes apply is not required for this loop.
- The newer Obsidian proposal chain is canonical for future durable proposals.
- The current Ollama planner is not the canonical future kernel.
- Success is judged by lower starting friction and meaningful action, not schema success alone.

Canonical record:
`docs/adr/0008-laptop-task-initiation-kernel.md`

## 2026-07-23 - Narrow task-initiation contracts to five boundary candidates

Status: accepted

Decision:
Narrow the Milestone 1 candidate from 13 schemas to five stable boundary contracts: stuck, card, response, context, and proposal. A provisional card_receipt is documented but excluded from the frozen set (final shape validated in Milestone 3). Outcome is explicitly deferred to Milestone 5. Internal persistence structures (interaction, run, queue, idempotency, error, transition) are unversioned private records. The public contracts use opaque UUIDv4 correlation rather than deterministic ti-* identifiers. Server expiry and first-response-wins are authoritative.

Why:
Only the five message-boundary schemas are genuine interoperability contracts that need frozen identity before transport implementation. Internal records can remain private to the kernel's SQLite store. The narrow set preserves ADR 0008's known-task, laptop-kernel, proposal-only, TaskNotes-safe boundary while removing unnecessary public schema surface.

Consequences:
- Milestone 1 exit requires these five validators and private reducer to pass pure scenarios.
- Milestone 3 freezes the Receipt shape only after live Tasker posting-evidence tests.
- Milestone 5 freezes the Outcome shape only after producers exist.
- Corrected code/docs/tests are still required before Milestone 1 completion.

## 2026-07-23 - Use a three-table SQLite task-initiation kernel skeleton

Status: accepted

Decision:
Milestone 2 uses a synchronous reusable Python kernel plus a thin local CLI. Laptop-local XDG state is stored in standard-library SQLite with one aggregate snapshot table, one immutable message/replay-result table, and one Card-routing table. Writers use explicit `BEGIN IMMEDIATE`; initial Stuck preparation and Shrink/Blocked follow-up Card preparation each commit atomically. Ordinary Responses reconcile only their owner; all-interaction deadline advancement is explicit.

Why:
This is the smallest dependency-free design that proves restart safety, exact replay, concurrent first-response-wins, corruption refusal, and deterministic deadlines across local processes without manufacturing durable intermediate work.

Consequences:
- Context-only, Proposal-only, queued, attached-task-only, and preparing states are not durable.
- Exact replay validates its owning aggregate, reservation, result, and Card routes without mutation.
- The local placeholder worker is deterministic and makes no model call.
- Tasker transport/authentication, Receipt, model/provider work, TaskNotes mutation, Outcome/evaluation, and service wiring remain later milestones.
- Milestone 2 is not marked complete until human review.

## 2026-08-10 - Accept core Tasker transport and freeze Card Receipt v1

Status: accepted

Decision:
Treat the observed real-device Stuck → Card → Receipt → Start → closed-Card path as sufficient to unblock Milestone 4. Freeze `task_initiation_card_receipt.v1` with exactly `receipt_id`, `card_id`, and `posted_at_epoch`, meaning one successful Card-notification posting occurrence for a Card. Multiple distinct Receipt IDs for the same Card are valid evidence occurrences; the earliest valid posting is the first-known presentation time. The current Tasker adapter normally emits at most one Receipt per Card. Keep Receipt transport-only and non-closing. Keep the repository bridge default off; live hosts opt in explicitly.

Why:
The real phone/laptop path has demonstrated the core transport boundary, including recovery from the earlier Tasker `/false` scanner failure. Continuing to block bounded-context/model work on every phone reliability edge case would over-invest in adapter mechanics before proving the AI proposal adds value. At the same time, claiming unrun offline/reboot cases as verified would weaken the project's evidence discipline.

Consequences:
- Card Receipt v1 joins the frozen boundary set; Outcome remains deferred.
- Exact export normalization, Shrink/Blocked/Defer live evidence, offline/reboot recovery, local expiry presentation, and other phone hardening become a pre-Milestone-6 gate rather than a Milestone-4 blocker.
- Device/surface identity is not added to v1. Re-posts of the same Card may use additional Receipt IDs without widening the schema; requirements that need attribution to a particular device/surface require a new version or separate transport metadata.
- The current Tasker adapter does not execute the Card countdown. Any future countdown remains local and side-effect-free.

## 2026-08-10 - Preserve deterministic baseline and use provider shadow mode first

Status: accepted

Decision:
Before remote model proposals become user-facing, collect a read-only mechanical baseline from existing kernel state plus immutable Card Receipt evidence, then run the first provider in shadow mode against the deterministic proposal worker.

Why:
Mechanical correctness and product usefulness are different questions. Keeping deterministic proposals user-facing during initial API evaluation makes it possible to measure whether the model actually improves tiny-start quality without simultaneously changing the intervention being evaluated.

Consequences:
- `task_initiation_baseline.py` derives timing/action/revision evidence without defining `task_initiation_outcome.v1`.
- Task labels are omitted from baseline output by default.
- Milestone 4 begins by projecting the bounded Current Situation and deriving the production allowlisted context from it, then adds one narrow provider and budgets, then shadow evaluation.
- No second durable model-request queue, broad vault browsing, multi-provider framework, or runtime agent harness is introduced without demonstrated need.

## 2026-08-11 - Separate declared-intent resolution from task selection

Status: accepted

Decision:
Treat deterministic resolution of the user's already-declared current intention as part of the first task-initiation architecture. Milestone 4 will compose user-owned planning state with existing local observation evidence into a bounded `Current Situation` before model integration. Autonomous task selection or daily reprioritization remains outside the first sequence.

Why:
The repository already contains substantial but distributed planning/context and observation infrastructure: Obsidian context, explicit sessions, passive Tasker phone telemetry, ActivityWatch, Anki/app evidence, coach alignment logic, and context providers. The previous phrase "already-known task" could be misread as requiring the phone trigger to name the task even when the user's current schedule/plan already does so. That obscures the intended product and risks duplicating monitoring/context systems.

Consequences:
- Intent Resolution means identifying what the user already chose; Task Selection means deciding what the user ought to do. They remain separate capabilities.
- Resolver inputs may be extended, with tests and an explicit migration decision, from the current explicit task → active session → description resolver to include a fresh current scheduled/planned item. Milestone 4 must define exact precedence/freshness without allowing a stale schedule to override a fresher or more specific explicit current intention.
- Long-term goals may contextualize a resolved task but do not silently override a specific current plan/session.
- Existing phone/desktop/Anki/context components are reused as observation inputs; adapters continue to record evidence rather than judgments.
- A canonical `Current Situation` is a recomputable projection, not a new source of truth. It should keep intent status, observation status, activity relation, intervention availability, freshness/clock confidence, uncertainty, and provenance conceptually separable before any provider call.
- Aligned activity should normally produce silence; ambiguous evidence should reduce intervention pressure; likely mismatch does not imply the user is currently available to be interrupted.
- Milestone 4 does not require passive mismatch to trigger user-facing nudges automatically. The explicit Stuck path can remain the first delivery surface while proactive policy is evaluated separately.
- Model-facing context is derived from the bounded Current Situation and remains allowlisted; the provider never receives raw monitoring access or whole-vault browsing authority.

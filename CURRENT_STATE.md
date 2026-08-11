# Current state

Snapshot date: 2026-08-10.

This file records what is true in the repository now. It separates implemented behavior, partial behavior, runtime defaults, unresolved architecture, and planned work. Code and tests remain authoritative when this file drifts.

## Repository verification represented by this snapshot

The archived repository was reviewed as source code and documentation:
- all Python sources compiled successfully in the review environment;
- the repository smoke suite and the canonical task-initiation full gate passed in the target Nix environment;
- documentation link/drift checks passed in the reconstructed repository layout;
- no Nix evaluation, NixOS rebuild, systemd service run, live vault mutation, Tasker interaction, Ollama inference, or remote API call was verified in that environment.

Passing smoke tests prove important protocol mechanics. They do not yet prove usefulness in daily life or correctness on the target machine.

## Implemented now

### Safety and authority

- `action-bridge` processes the canonical live action queue with validation, stable-file checks, idempotency records, processing journals, explicit handlers, and conservative replay behavior.
- `ACTION_CAPABILITY_POLICY` inventories named action capabilities alongside the transitional numeric authority level.
- `recovery.target.start` is the first completed default-off named capability migration and requires explicit opt-in.
- `promote_task_proposal` / `promote_proposal` are disabled legacy actions and do not write real TaskNotes.
- Anki task output supports `off` and `propose`; raw legacy direct mode falls back to proposal behavior.

### Obsidian and proposal boundary

- Obsidian ingress, intent planning, proposal actions, approval bridging, reviewed proposal artifacts, and TaskNotes-compatible draft generation are implemented.
- `llm_proposal_contract` rejects direct-execution fields and produces schema-bound proposal packages.
- The current reviewed TaskNotes path reaches deterministic validation:

```text
intent
  -> proposal
  -> explicit decision
  -> reviewed proposal
  -> TaskNotes-compatible draft
  -> deterministic dry-run validation
```

- `tasknotes_apply_validator` verifies approval identity, schemas, forbidden fields, target safety, collisions, and idempotency inputs.
- The final atomic write into real TaskNotes is not implemented.

### Context, interaction, recovery, and outcomes

- `agent_context` and `context_providers` build bounded read-only context snapshots.
- `tasknotes.read_context` is implemented with provenance, freshness, limits, safe-off behavior, and prompt-boundary omission of raw content and absolute roots.
- Interaction lifecycle and projection helpers model active nudges, questions, expiry, clear reasons, and phone interaction state.
- Recovery proposal construction and deterministic proposal gating are implemented.
- Intervention event records, outcome summaries, statistics, and an outcome reporter exist.
- Phone, dialog, session, coach, recovery, intervention, Anki, vault, and planner services/modules exist, with several automatic triggers intentionally disabled.

### Task-initiation kernel skeleton

- XDG-local permission-restricted SQLite (`$XDG_STATE_HOME/perseverance-ai/task-initiation/kernel.sqlite3`) with exactly three private tables (`interactions`, `messages`, `card_index`), `user_version=1`, and `journal_mode=DELETE`.
- `task_initiation_schema.py` is the single SQLite schema authority: version, DDL, expected structural signature, diagnostics, and production validation derive from the same definition; the store owns paths, connections, transactions, and migration rollback.
- Synchronous `BEGIN IMMEDIATE`/`COMMIT`/`ROLLBACK` transaction control; atomic initial Stuck preparation and Shrink/Blocked follow-up Card preparation each commit as one transaction.
- Corruption-checked immutable replay: exact Stuck and Response replay validates owning aggregate, reservation, result, and Card routes without mutation.
- First-response-wins: `BEGIN IMMEDIATE` serializes concurrent writers; exactly one Response commits per Card.
- Owner-only Response reconciliation: `respond` reconciles only the Card owner; explicit fixture-free `reconcile` advances all nonterminal interaction deadlines.
- Deterministic no-model placeholder worker produces validated Context, Proposal, and Card.
- Redacted seven-command CLI (`python -m ai_system.task_initiation_cli`): `init`, `ingest-stuck`, `show`, `list-active`, `respond`, `reconcile`, `check-db`.
- Read-only pre-Outcome baseline reporter (`python -m ai_system.task_initiation_baseline`) derives mechanical trigger/post/response/Start latency and action/revision counts from validated kernel state plus optional immutable Receipt events; task labels are omitted by default. It does not define or persist `task_initiation_outcome.v1`.
- Expected task-initiation failures use one dependency-free taxonomy in `task_initiation_errors.py`; persistence, kernel, and CLI import the same class identities directly.
- Verified through the canonical task-initiation full gate, including deterministic lifecycle, corruption/integrity, schema-signature, dependency-boundary, manifest-backed public acceptance, and bounded generated Hypothesis state-machine checks. Exact command evidence belongs in `workflow/VERIFICATION_LOG.md`. No NixOS rebuild, systemd service, phone, model/provider, live vault mutation, or remote call was exercised.

### Development and verification
- Repository smoke tests cover action processing, context, Obsidian contracts, proposal gates, interaction lifecycle/projection, recovery, sessions, phone/desktop behavior, TaskNotes validation, planner output mechanics, and task initiation. The task-initiation suite owns its own fast and full runners so its test inventory is not duplicated here.
- `dev/run-obsidian-agent-loop.sh` provides an operator/development loop for exercising the Obsidian proposal chain.
- Documentation and patch verification scripts exist under `dev/llm/`.

## Effective repository defaults

The top-level Nix composition currently expresses these defaults:

- local Ollama module enabled;
- Ollama CPU package selected;
- `llm-planner` enabled but its timer disabled;
- `dialog-bridge` enabled but its timer disabled;
- `recovery-trigger` disabled;
- `task-initiation-bridge` is implemented and core live transport is accepted; repository default remains disabled so each live host opts in explicitly;
- `intervention-outcomes` timer enabled;
- `coach-daemon`, phone bridge, Anki bridge, session manager, action bridge, and recovery manager enabled;
- action authority level remains `2` as a transitional coarse guard;
- `ALLOW_RECOVERY_TARGET_START` defaults off;
- Anki task output defaults to `propose`.

These are repository defaults, not proof of the live target-machine configuration.

## Strong current properties

- LLM-facing paths are proposal/review/draft oriented rather than silent-execution paths.
- Real TaskNotes mutation is absent from current AI execution paths.
- Atomic replacement is used for many state and protocol artifacts.
- Action replay is conservative and ambiguous/stale runs can be moved to manual review.
- Passive phone telemetry is separated from intentional action commands.
- Prompt context is bounded and provenance-aware.
- The implementation is decomposed into narrow, testable components.

## Partial or transitional behavior
- Task-initiation boundary contracts now have six frozen validators: Stuck, Card, Response, Context, Proposal, and Card Receipt v1. Card Receipt was frozen after core real-device transport evidence as one successful Card-notification posting occurrence for a Card; distinct Receipt IDs may represent independent re-posts. It remains transport-only and non-closing. Outcome evidence is still deferred to Milestone 5.

- The deterministic local kernel skeleton plus Tasker/Syncthing transport have passed the core real-device path: phone Stuck publication, Syncthing ingress, bridge processing, Card projection back to the phone, notification Receipt, Start Response, and Card retirement. The shell-backed `1.1.2-observable` scanner removed the earlier `/false` failure and exposes normal scanner exit states. Exact export normalization and several offline/reboot/response-variant hardening cases remain before the real-use trial, but they no longer block Milestone 4. Remote provider integration, production context assembly, Outcome evidence, and real-use evaluation remain unimplemented.
- Named capabilities exist, but numeric action authority and several default-enabled gates remain transitional.
- TaskNotes apply validation exists; real apply, atomic mutation, conflict recovery, and authoritative apply journaling do not.
- Two proposal families still coexist in code. ADR 0008 selects the newer Obsidian proposal/approval/task-draft chain as the direction for future durable proposals and treats the older `llm-planner`/`AI/proposed-tasks` surface as legacy/specialist compatibility pending adaptation or retirement.
- Interaction and outcome records are mechanically useful, but the end-to-end personal learning loop is not canonical.
- Goal IDs and intervention references exist, but values, goals, projects/habits, commitments, sessions, interventions, and outcomes are not yet one first-class hierarchy.
- Cooldowns and TTLs exist, but a holistic attention/receptivity policy is not enforced across all producers.
- JSONL files are evidence logs, not specified crash-safe, writer-serialized, tamper-evident audit records.

## Accepted near-term architecture direction

ADR 0008 accepts a narrow first product loop and target runtime:

- the first loop addresses inability to begin an already-known task;
- Tasker is the first required interaction adapter;
- a deterministic kernel runs on the laptop and owns event lifecycle, queueing, state, validation, and outcomes;
- one remote API provider is used first behind a narrow provider interface;
- model context starts with a code-enforced allowlist rather than whole-vault retrieval;
- Tasker/laptop/API unavailability is handled through bounded queues, retries, idempotency, expiry, and supersession;
- durable tasks, note edits, calendar changes, messages, and consequential actions remain approval-gated;
- real TaskNotes apply is not required for the first loop;
- success is evaluated through start behavior, meaningful engagement, friction, and burden.

This direction is partially implemented. The deterministic local kernel and core target-phone Syncthing/Tasker transport path now work, Card Receipt v1 is frozen, and the safe repository default remains off. Pre-trial phone hardening is still open. The repository still lacks the production allowlisted context runtime, remote provider adapter/shadow mode, Outcome evidence, and real-use evaluation.

## Model runtime status

The implemented planner remains Ollama-specific and configured for local models. There is no provider-neutral model adapter or remote API implementation in this repository.

ADR 0008 now establishes the target direction:

- one API provider first behind a narrow adapter;
- local secret ownership;
- schema-bound outputs and deterministic validation;
- data-minimized allowlisted context;
- bounded request, token, latency, retry, expiry, and cost policies;
- no multi-provider router or general autonomous harness in the first loop;
- the old Ollama planner is not the canonical future kernel and may remain only as legacy/specialist code until deliberately adapted or retired.

## Product maturity

The repository currently proves mechanical safety and protocol behavior more strongly than product usefulness.

It does not yet establish through real-use evaluation that interventions reliably:

- reduce time to start;
- select the right next action;
- reduce felt burden or shame;
- recover gracefully after avoidance;
- improve meaningful completion rather than notification interaction alone.

## Do not assume

- Do not assume repository defaults equal the live target-machine state.
- Do not assume roadmap items are implemented.
- Do not assume smoke tests are product evaluations.
- Do not assume JSONL evidence is an authoritative audit trail.
- Do not assume the older proposal surface has already been adapted or retired; ADR 0008 settles the direction for new work, not the current implementation.
- Do not assume a remote API provider is already integrated.
- Do not assume any LLM output may directly execute actions or mutate TaskNotes.

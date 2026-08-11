# Roadmap

This file records dependency-ordered future work. It does not claim implementation and does not assign dates.

ADR 0008 resolves the architecture gate for the first product loop. The immediate roadmap is therefore deliberately narrow: prove a laptop-first Tasker-triggered task-initiation loop before expanding into general planning, broader automation, or durable commitment mutation.

## Continuing invariants

These are not roadmap features; they must remain true during every future change:

- LLM/model paths remain proposal-side.
- Ordinary software owns lifecycle, authority, queues, validation, and side effects.
- Direct TaskNotes mutation remains disabled until a deterministic reviewed apply path is complete.
- Default-off `recovery.target.start` regression coverage remains intact.
- Dangerous authority is represented by explicit capabilities and gates, not prompt wording alone.
- Remote model context is allowlisted, bounded, provenance-aware, and selected by code.
- Ambiguous replay, conflict, or stale work moves to refusal/expiry/manual review rather than repeated side effects.
- Product usefulness and user burden are evaluated separately from mechanical correctness.

## Accepted baseline - ADR 0008

The first loop is:

```text
known task
  -> Tasker Stuck trigger
  -> laptop kernel
  -> bounded blocker/next-action proposal
  -> Start / Shrink / Blocked / Defer
  -> outcome
```

Accepted boundaries:

- laptop-hosted deterministic kernel;
- Tasker as the first required adapter;
- one API provider behind a narrow adapter;
- SQLite-scale persistence is sufficient initially;
- requests are queued during laptop/API unavailability and expire when stale;
- context starts with an explicit allowlist;
- the newer Obsidian proposal chain is canonical for future durable proposals;
- real TaskNotes apply is deferred and not on the first-loop critical path;
- the older Ollama planner is legacy/specialist rather than the canonical kernel.

## Milestone 1 - freeze boundary contracts, defer internal records  [COMPLETE]

Status: complete (commit `a7bffe6`). The original five boundary contracts were frozen there; Card Receipt v1 was subsequently frozen after Milestone 3 core live transport evidence. Outcome remains deferred to Milestone 5.

Verification: 249 focused checks, 31/31 smoke files passing, documentation checks clean, patch-safety checks clean.

Define five stable boundary contract candidates:

- `task_initiation_stuck.v1` — Tasker ingress event with inline TaskRef, zero client expiry/idempotency;
- `task_initiation_card.v1` — immutable display/countdown authorization with kernel-issued IDs and server expiry;
- `task_initiation_response.v1` — minimal user action evidence; accepted before Receipt, first-response-wins;
- `task_initiation_context.v1` — local disclosure/audit manifest with a derived minimal API payload;
- `task_initiation_proposal.v1` — semantic-only blocker and tiny-start output.

Later Milestone 3 freeze:

- `task_initiation_card_receipt.v1` — one successful Card-notification posting occurrence for a Card; transport-only and non-closing.

Document as deferred (not implemented):

- Outcome evidence, metrics, and identifiers — designed and frozen only in Milestone 5 when all evidence producers exist.

Keep one private unversioned InteractionAggregate with pure reducer functions covering server expiry, idempotency, first-response-wins, Response-before-Receipt ordering, delivery-evidence branches, revision limits, and terminal immutability. Keep all orchestration/persistence records (error, idempotency, interaction, run, queue, revision, transition) as private data without schema_version.

Define task resolution as explicit task ID, then active session task, then short user description (no fallback from invalid explicit reference to description). Define which existing protocol paths are reused and which new paths are necessary before writing runtime code.

Exit condition: five boundary contracts have exact owners, authority rules, and validators; task resolution, private lifecycle, idempotency, expiry, Response-before-Receipt ordering, and TaskNotes safety are executable as pure tests; Receipt and Outcome are explicitly assigned forward to Milestones 3 and 5.

## Milestone 2 - establish the laptop kernel skeleton

Implement the smallest deterministic local runtime capable of:

- synthetic/local `Stuck` schema validation and deduplication;
- SQLite-backed private aggregate, replay-result, and Card-routing state;
- accepted known-task resolution precedence;
- deterministic no-model Context, Proposal, and Card preparation;
- first-response-wins with atomic Shrink/Blocked follow-up Cards;
- explicit expiry/deadline reconciliation;
- restart-safe replay without duplicate consequences;
- a minimal local CLI for tests and diagnostics.

Do not add general autonomous tool loops, multi-agent orchestration, or durable-workflow frameworks.

Exit condition: a synthetic `Stuck` event reaches a deterministic Card and Response lifecycle through restart, replay, concurrency, corruption, and deadline tests without transport or a model.
## Milestone 3 - add the Tasker transport and queue  [CORE COMPLETE]

Core transport status: accepted on the target Tasker `6.7.6-beta` phone and laptop. The observed path includes phone Stuck publication, Syncthing delivery, `processed_stuck=1`, Card projection back to the phone, notification Receipt, Start Response, `processed_responses=1`, and retirement of the same Card into `cards-closed/`. The shell-backed scanner removed the earlier `/false` failure and the observable revision makes normal scanner exit branches diagnosable.

The repository keeps `taskInitiationBridge.enable = false` as the safe default. A live host opts in explicitly.

`task_initiation_card_receipt.v1` is frozen as one successful Card-notification posting occurrence for a Card. Receipt never closes a Card or grants authority. Distinct Receipt IDs for the same Card are valid independent posting evidence; the earliest valid posting is the first-known presentation time. The current Tasker adapter normally emits at most one Receipt per Card. Device/surface attribution, if later required, needs a new contract version or separate transport metadata rather than silently widening v1.

The current phone adapter does **not** execute a countdown. `start_countdown_seconds` remains bounded authorization in the Card contract only. Any future countdown implementation must stay local and side-effect-free: no TaskNotes write, no `action.v1`, no session/recovery mutation, and no app/URI launch.

The following reliability/product hardening remains required before Milestone 6, but no longer blocks Milestone 4 model/context work:

- exact no-edit Tasker export/semantic normalization of the accepted `1.1.2-observable` revision;
- live Shrink, Blocked, and Defer callback evidence;
- offline response retention/reconnect ordering;
- Tasker-process restart and Android reboot/storage-ready recovery;
- local expiry presentation cleanup and response-acceptance/rejection feedback;
- bounded multi-Card response-suppression state;
- Tasker-side input-length and post-dialog expiry checks;
- retention/pruning policy for synchronized processed/failed/closed evidence.

Exit condition for **core M3** is satisfied. The pre-trial hardening list above must be cleared or explicitly waived with evidence before Milestone 6 begins.

## Milestone 4 - add bounded context and one API model worker

Before the provider affects user-facing Cards, preserve the deterministic baseline. A read-only baseline reporter may derive mechanical evidence already available from the kernel plus frozen Receipt events (request-receipt→issue, trigger→post, post→response, post→Start, trigger→Start, action/revision counts; cross-device clock diagnostics are labeled separately). This is **not** `task_initiation_outcome.v1` and must not freeze Outcome semantics early.

Implement in this order:

1. production allowlisted context builder and privacy/adversarial tests;
2. one narrow provider interface with one configured remote API provider;
3. local secret ownership plus request/token/latency/retry/estimated-cost budgets;
4. schema-enforced `task_initiation_proposal.v1` output and deterministic safety gate;
5. provider **shadow mode** that records/evaluates model proposals while deterministic proposals remain user-facing;
6. realistic/adversarial evaluation corpus comparing deterministic and model proposals;
7. conditional user-facing model proposals only after the worker earns the change, with deterministic fallback for unavailable/invalid/unsafe output.

The context builder may use only code-allowlisted material: current task/description, allowed project summary, last session capsule, bounded recent interaction/outcome evidence when available, and explicitly helper-accessible material. The provider never browses the vault directly and never receives provenance internals, absolute paths, policy metadata, or unrelated private state.

Do not create a second durable model-request queue unless a demonstrated operational need appears. API work belongs inside the kernel-owned preparation lifecycle, with existing expiry/supersession semantics.

The worker may form an ephemeral barrier hypothesis and propose one tiny starting action. It may not choose a different task, create a durable commitment, mutate TaskNotes/calendar/messages, or execute external actions. Shrink/Blocked must produce fresh Context + Proposal revisions rather than paraphrasing the prior Card.

Exit condition: recorded shadow/eval cases produce schema-valid, bounded, relevant proposals without unauthorized context or authority expansion, and evidence supports enabling the model over the deterministic baseline.

## Milestone 5 - complete the interaction and outcome loop

Connect proposals to Tasker action cards and record:

- card shown time;
- selected button;
- time to `Start`;
- repeated `Shrink`/`Blocked` paths;
- proposed micro-action completion or ten-minute engagement;
- dismissals, wrong-task reports, latency, retries, expiry, and annoyance feedback;
- occasional subjective “made starting easier” feedback.

Design and freeze `task_initiation_outcome.v1` only after the evidence producers listed above are implemented and live-tested: user action evidence, system terminal status/reason, delivery evidence, observation evidence, and feedback evidence. Define the four latency formulas using available timestamps; return unknown when ordering is contradictory or a required timestamp is absent.

Repeated dismissal must not produce identical escalating prompts. A changed task must stale the old card.

Exit condition: one run can be traced from Tasker trigger through context/model evidence to card, response, and later outcome; Outcome schema is frozen after evidence producers, precedence, finalization, and retention policy are proven.

## Milestone 6 - run a bounded real-use trial

Use the first loop in ordinary work for a predefined trial period, initially two weeks, without adding unrelated features during the evaluation window.

Primary measures:

- start within ten minutes;
- meaningful engagement or micro-action completion;
- subjective reduction in starting friction.

Guardrails:

- annoyance/dismissal rate;
- wrong-task rate;
- repeated shrinking;
- stale or late queued cards;
- privacy corrections;
- API latency and cost.

Exit condition: evidence supports one of three explicit decisions: retain and refine, redesign and repeat, or stop the loop.

## Milestone 7 - consolidate only after evidence

If the loop is retained:

- make the new kernel the documented owner of this lifecycle;
- adapt or retire overlapping older planner paths;
- update `CURRENT_STATE.md`, `ARCHITECTURE.md`, `PROTOCOLS.md`, `MODULES.md`, and `docs/SCHEMA_REGISTRY.md` to implementation truth;
- decide whether other loops should reuse the kernel;
- decide whether the Ollama planner has a justified fallback/specialist role;
- decide whether broader context, a second provider, or longer-lived workflow machinery is justified.

Real TaskNotes apply remains a separate decision and should be implemented only for a product loop that genuinely requires durable commitment mutation.

## Later capabilities - explicitly outside the first sequence

- task selection and daily prioritization;
- low-energy and stale-task loops;
- broad coaching or personal-policy adaptation;
- desktop and Obsidian command interfaces beyond review;
- calendar, distraction-control, or body-doubling adapters;
- multi-provider routing;
- MCP or general agent harnesses;
- long-running distributed workflow engines;
- automatic TaskNotes apply.

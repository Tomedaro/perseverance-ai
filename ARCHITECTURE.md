# Architecture

> Inherited August design/implementation reference, not the active target architecture.
> [Foundation 02](docs/foundation/02_TARGET_ARCHITECTURE.md) and [ADR 0009](docs/adr/0009-standalone-foundation.md) supersede conflicting ownership, provider sequencing, and interpretation/policy guidance here.
> Existing code/contracts have not changed through documentation adoption; see [current state](CURRENT_STATE.md).

## Purpose

This subsystem is a local-first, inspectable, recovery-oriented goal-achievement companion. It coordinates context, reflection, planning, review, bounded interaction, and selected live actions without turning a model into an unrestricted controller.

The architectural rule is:

```text
ordinary software owns lifecycle and authority;
models provide bounded proposal-side judgment.
```

## System surfaces

| Surface | Role |
| --- | --- |
| AI vault | Machine-readable queues, state, projections, drafts, events, reports, and evidence. |
| Obsidian | Human review, explanation, planning, and interaction surface. |
| TaskNotes | Durable human commitment surface. |
| Phone/desktop | Low-friction capture, telemetry, notifications, and bounded commands. |
| Context providers | Read-only normalization of relevant evidence. |
| Planner/model workers | Structured proposals, summaries, classifications, and drafts. |
| Deterministic gates | Validation, authority checks, idempotency, and safe mutation. |

## Canonical product operating model

The product should be understood as a reconciliation loop between **declared intent** and **observed activity**, not as a chat interface or a model-controlled planner.

```text
user-owned planning state                 local observation instruments
Obsidian / TaskNotes / sessions           Tasker / ActivityWatch / Anki / browser when available
             |                                           |
             v                                           v
      intent projection                           observation projection
             |                                           |
             +--------------------+----------------------+
                                  v
                          Current Situation
             intent / observation / relation / availability
              freshness / uncertainty / provenance
                                  |
                         deterministic policy
                         /                  \
                    stay silent          help candidate
                                              |
                                      bounded Context
                                              |
                                      optional model
                                              |
                                        intervention
                                              |
                                      outcome evidence
```

### Declared Intent

Declared Intent is what the user has already chosen, scheduled, or explicitly said they are doing. Sources may include an explicit task supplied with the interaction, an active session, a current scheduled/planned item represented in Obsidian, and other deliberately user-owned commitment state.

The intent projector may resolve among these sources by deterministic precedence and freshness rules. It may not invent a new priority or silently replace the user's plan with a task chosen by a model.

### Observed Activity

Observed Activity is factual or bounded evidence about what appears to be happening: Tasker phone events, ActivityWatch window/AFK state, Anki/app open-close events, session evidence, and browser/domain evidence when such instrumentation is actually available. Observation adapters report facts; they do not declare that the user is productive, procrastinating, or successfully studying.

### Current Situation

`Current Situation` is the canonical **derived projection** that reconciles declared intent and observed activity. It should not be modeled as one flat enum that mixes different dimensions. Keep at least intent availability/freshness, observation activity/freshness, activity relation, intervention availability, uncertainty/confidence, and evidence provenance separable so that, for example, `idle`, `no declared plan`, and `ambiguous relation` are not treated as interchangeable states.

The projection is recomputable and non-authoritative: source planning records and source observations remain the evidence of record. Normalization should preserve source identity plus occurrence/receipt time where available, tolerate concurrent phone/desktop evidence, and avoid copying raw telemetry into a second durable history merely to classify the present moment. Any inferred capacity/receptivity signal must retain provenance and uncertainty rather than becoming a durable psychological fact.

When intent and observation align, the expected behavior is normally silence. Sustained mismatch may create an intervention candidate, but does not by itself authorize an action or prove that the user has failed. A changed plan, break, stale schedule, or unavailable/interruption-sensitive moment must remain valid explanations. Ambiguity should reduce confidence and intervention pressure. Intervention availability primarily gates proactive delivery; an explicit user-initiated Stuck request is itself evidence that help is wanted and should not be silently suppressed by a passive interruptibility heuristic.

This projection is only partially implemented today. The repository already has substantial intent/context and observation substrate, but it does not yet have one canonical cross-device `Current Situation` derivation consumed by task initiation.

## Current implementation topology

```text
Phone telemetry ----------> phone-bridge -------------------+
Tasker/live commands ------> AI/inbox/actions --------------+--> action-bridge
Desktop question answer ---> dialog-bridge action file ------+       |
                                                                  state/events/actions

Local sources ---> context providers ---> context_hub / agent_context
                                          |                  |
                                          |                  +--> recovery trigger/proposals
                                          +--> older llm-planner (Ollama)
                                          +--> Obsidian prompt/proposal packages

Obsidian input
  -> obsidian ingress
  -> intent
  -> deterministic or LLM proposal contract
  -> review action
  -> approval bridge
  -> reviewed proposal
  -> TaskNotes-compatible draft
  -> TaskNotes apply validator
  -X-> real TaskNotes write (not implemented)

Intervention/action/recovery evidence
  -> interaction projection
  -> intervention outcomes/statistics
```

This topology contains many kernel components, but orchestration is distributed. There is no implemented canonical general event router that owns every run from ingress through later outcome. ADR 0008 establishes the target owner for the first product loop without pretending that this runtime already exists.

## Architectural layers

### 1. Interaction adapters

Tasker, phone files, desktop notifications, Obsidian commands, and future launchers should translate user/environment signals into typed events or intents. They should contain little behavioral intelligence.

### 2. Event and state layer

- Queue entries represent commands or intents.
- State files are materialized current views.
- Projection modules derive interaction views from lifecycle evidence.
- Event/JSONL records are evidence, not automatically authoritative audit history.
- A future canonical run identity should connect trigger, context, proposal, decision, action, and outcome.

### 3. Context layer

Context providers normalize bounded facts from local sources. Retrieval must decide what a model receives; a model should not roam the vault to choose its own private context.

Provider results should carry:

- source/provenance;
- observed and generated timestamps;
- freshness/expiry;
- limits and omissions;
- availability/warnings;
- no mutation authority.

### 4. Policy and routing layer

Current policy is distributed across Nix options, environment variables, `ACTION_CAPABILITY_POLICY`, deterministic gates, lifecycle helpers, and producer-specific logic.

ADR 0008 selects a deterministic laptop-side kernel as the target owner of first-loop route selection. Hard enforcement remains in deterministic validators and action adapters rather than in prompt instructions.

### 5. Planner/model layer

Models may classify, summarize, propose, draft, and explain. Model outputs that affect software behavior must cross a schema boundary and deterministic validation.

Most events should remain model-free. Model calls are appropriate only when judgment is necessary, such as:

- interpreting an ambiguous capture;
- diagnosing a blocker;
- proposing a small next action;
- decomposing a project;
- summarizing weekly patterns.

### 6. Review and approval layer

Obsidian-facing artifacts make proposals inspectable. Approval records must identify the proposal/intent being approved and must not be treated as broad execution authorization.

### 7. Action adapters

`action-bridge` currently owns intentional live actions from `AI/inbox/actions/*.json`. It validates capabilities, journals processing, enforces idempotency, and calls explicit handlers.

The numeric authority level is transitional. Named capabilities are the direction of travel.

### 8. Outcome and learning layer

Interaction projection and intervention outcome modules provide mechanical outcome evidence. The future learning kernel should store:

```text
evidence
  -> bounded hypothesis
  -> proposed policy/intervention
  -> human feedback
  -> observed outcome
  -> correction, expiry, or revision
```

It should not silently convert a few events into permanent personality claims.

## TaskNotes boundary

TaskNotes is not an LLM scratchpad.

Current implemented chain:

```text
intent/proposal
  -> explicit review decision
  -> reviewed proposal
  -> TaskNotes-compatible draft
  -> deterministic apply validation
```

Current missing chain:

```text
validated apply request
  -> atomic write to configured TaskNotes root
  -> apply journal/result
  -> conflict and replay handling
```

Direct legacy promotion remains disabled.

## Proposal-surface transition

Two proposal families coexist in the implementation:

1. older `llm-planner` reports, nudges, questions, and `AI/proposed-tasks`;
2. newer Obsidian intents, proposals, approvals, and task drafts.

ADR 0008 selects the newer Obsidian chain as the canonical direction for future durable proposals. The older planner surface is legacy/specialist compatibility until deliberately adapted or retired. New features must not create a third proposal protocol.

The first task-initiation loop produces an ephemeral action card and outcome evidence; it does not need to create a durable proposal or TaskNote.

## Model-runtime transition

The current planner is coupled to local Ollama. ADR 0008 accepts API-hosted reasoning for the first product loop because laptop hardware is limited.

The target remains provider-neutral at the application boundary while deliberately supporting only one configured provider first:

```text
kernel/task contract
  -> narrow provider adapter
  -> schema-bound model result
  -> deterministic validator
```

Changing providers must not widen authority. Remote use requires local secret ownership, allowlisted context minimization, cost/latency/request budgets, retry policy, and stale-request expiry. Multi-provider routing, autonomous harnesses, and model-controlled vault browsing are outside the first loop.

## Accepted first-loop kernel shape - not yet implemented

```text
validated event
  -> append evidence / reduce current state
  -> deterministic route decision
       -> no intervention
       -> deterministic handler
       -> bounded skill/model invocation
  -> context packet selected by code
  -> schema-bound proposal
  -> validator and capability gate
  -> human approval where required
  -> deterministic action adapter
  -> action/run result
  -> later outcome linkage
```

The first implementation runs on the laptop and is triggered through Tasker. It addresses a task the user already declared and that ordinary code can resolve; it does not select priorities or create durable commitments. Tasker and API outages are handled by bounded queues with idempotency, expiry, and supersession.

The kernel should know when **not** to think. A done, snooze, start, dismiss, or fixed defer action usually requires no model call.

## Quality attributes

| Attribute | Architectural implication |
| --- | --- |
| Local-first | Full personal state remains local; remote models receive minimized context packets. |
| Inspectable | Important state, proposals, decisions, capabilities, and evidence are reviewable. |
| Recovery-oriented | Optimize for humane re-entry and safe silence, not escalating pressure. |
| Safe mutation | Side effects occur only through explicit deterministic adapters and gates. |
| Idempotent | Repeated or resumed processing must not duplicate consequences. |
| Modular | Skills/providers/adapters communicate through schemas and declared contracts. |
| Evaluated | Mechanical tests and product-usefulness evaluations are separate and both required. |
| Reversible | Personal-model claims and policies can be corrected, expired, or removed. |

## Current architecture questions

ADR 0008 resolves the blocking ownership questions for the first task-initiation loop. Remaining non-blocking implementation selections are tracked in `workflow/OPEN_QUESTIONS.md`. Future changes that alter the accepted boundary should be recorded in ADRs or `workflow/DECISIONS.md`, not buried in implementation comments.

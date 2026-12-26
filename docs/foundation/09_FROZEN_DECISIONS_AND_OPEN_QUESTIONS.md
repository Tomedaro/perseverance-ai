# 09 — Frozen Decisions and Open Questions

This file exists to prevent repeated architecture churn.

## A. Decisions to freeze now

### A1 — Product identity

Perseverance is an **assistive execution system**, not an autonomous task manager or general agent.

### A2 — Canonical task/planning source

TaskNotes/mdbase owns task/planning state.

Perseverance does not create a rival task database.

### A3 — Ambient observation owner

ActivityWatch is the preferred ambient activity source.

Perseverance owns task-relative interpretation, not low-level passive collection.

### A4 — Explicit phone interaction

Tasker remains the explicit low-friction phone edge for task-initiation actions until a demonstrably simpler/better surface exists.

### A5 — State-estimation boundary

Current Situation remains:
- internal;
- recomputable;
- deterministic for same inputs/as-of/policy;
- uncertainty-aware;
- separate from intervention policy.

### A6 — Receptivity boundary

`likely_diverged` does not mean `notify`.

Receptivity/burden is a separate gate.

### A7 — Model authority

Models propose. Deterministic code owns:
- contracts;
- persistence;
- lifecycle;
- capability enforcement;
- state transitions.

### A8 — Outcome before model

Do not introduce user-visible LLM-generated task-initiation interventions before the Outcome engine and deterministic baseline trial.

Answers the user asked for are not interventions; see [ADR 0014](../adr/0014-requested-answers.md).

### A9 — Progressive planning

Unscheduled/date/timed planning have different meanings.

Do not require exact timeboxing for all work.

### A10 — Missed plans

No silent automatic rollover/reschedule.

Historical intent remains evidence. Repair is explicit/proposed.

### A11 — Goal autonomy

Repeated nonprogress can trigger goal review, including park/drop/reframe.

The system is not allowed to infer that persistence is always correct.

### A12 — Data minimization

Raw telemetry remains in source systems when feasible.

Model input is allowlisted semantic context, never an automatic raw personal-data dump.

### A13 — Development repository

New development moves to `~/perseverance-ai`.

The NixOS repository becomes deployment/integration, not product-development source of truth.

### A14 — Development method

One bounded change at a time with explicit acceptance evidence.

Do not let OMP continue into the next roadmap phase automatically.

## B. Decisions explicitly deferred

These must not be "solved" opportunistically.

### B1 — Exact TaskNotes v5 adapter commands

Need live re-baseline and fixture capture from current `mtn`/mdbase format.

### B2 — Exact ActivityWatch installation/distribution on NixOS

Evaluate current packaged version, Tauri vs classic, Wayland behavior and existing config.

### B3 — ActivityWatch Android permissions/reliability on GrapheneOS

Must be tested on-device before replacing passive Tasker evidence.

### B4 — Exact relation classifier

Need real intent + canonical event fixtures.

Avoid static app/domain productivity labels.

### B5 — Outcome thresholds

5/15-minute windows are initial hypotheses, not truths.

### B6 — Proactive-intervention quota/cooldown

Calibrate during trial.

### B7 — Goal hierarchy storage

TaskNotes project/relationship/custom fields may suffice. Do not create a knowledge graph yet.

### B8 — Resume capsule generation

Start deterministic. Decide whether an LLM improves it only after real examples.

### B9 — Rich screen memory

OpenRecall/screenpipe only if concrete ambiguity/re-entry use cases justify the cost.

### B10 — Gamification

Only after core loop works and only tied to real progress.

### B11 — Commitment devices

Explicit opt-in only; exact mechanism later.

### B12 — Adaptive/learned intervention policy

Only after reliable outcome data and sufficient samples.

## C. Questions the next re-baseline must answer

1. What is the actual current HEAD and dirty state of the NixOS project subtree?
2. Did TaskNotes successfully migrate to v5, and what mdbase files/schema now exist?
3. What is the exact current `mtn` JSON output for:
   - unscheduled task;
   - date-scheduled task;
   - timed task;
   - timeblock;
   - recurring task if present?
4. Which ActivityWatch version is currently installed?
5. Which watchers are running on desktop?
6. Is `aw-watcher-web` installed and working in Firefox?
7. Is ActivityWatch Android installed/configured on the phone?
8. What current Tasker project/version remains operational?
9. Which old coach-daemon/passive telemetry services are currently active?
10. Can the existing repository tests run unchanged after history extraction?

## D. Architecture review trigger

Reopen a frozen decision only when one of these occurs:

- upstream tool changed materially;
- real-use evidence contradicts the decision;
- implementation reveals an invariant cannot be met;
- a simpler architecture demonstrably eliminates a component;
- privacy/security analysis requires it.

"New idea" alone is not enough.

# 05 — Roadmap and Evaluation

## Strategic rule

**Outcome evidence comes before LLM intervention generation.**

A smarter text generator cannot compensate for uncertainty about:
- what was intended;
- what actually happened;
- whether the intervention helped.

## Phase 0 — Extract and re-baseline

### Goal

Move canonical development to `~/perseverance-ai` without changing runtime behavior.

### Work

- extract `modules/programs/ai` with Git history;
- preserve original NixOS repo untouched;
- make standalone repo the development source of truth;
- record exact current live versions/state:
  - repository commit;
  - NixOS deployment wiring;
  - Obsidian version;
  - TaskNotes version / mdbase format;
  - ActivityWatch version/watchers/buckets;
  - Tasker project version;
  - current Syncthing paths.

### Exit criteria

- standalone repo clean;
- extracted root tree equals source subtree tree at extraction commit;
- existing tests can be run from standalone repo, or missing NixOS coupling is documented as Phase 0 work;
- no production deployment changed accidentally.

## Phase 1 — Declared Intent v2

### Goal

Use current TaskNotes/mdbase tooling to produce trustworthy intent candidates.

### Scope

- pin/evaluate `mtn`;
- read-only TaskNotes adapter;
- explicit interval/date semantics;
- linked/unlinked timeblock semantics;
- active-session integration;
- timezone/DST behavior;
- ambiguity preserved.

### Non-goals

- task selection;
- goal prioritization;
- automatic schedule mutation;
- LLM;
- recurrence engine implemented by us.

### Exit criteria

Fixtures + live read-only probe show:
- unscheduled task ≠ current intent;
- date-only schedule ≠ now;
- timed task/timeblock resolves correctly;
- due-only task ≠ current intent;
- overlap → ambiguity;
- explicit fresh session wins when appropriate;
- malformed/missing source fails conservatively.

## Phase 2 — Observation v2 via ActivityWatch

### Goal

Replace custom passive sensing with bounded canonical ActivityWatch evidence.

### Scope

- pin/evaluate ActivityWatch 0.14.x;
- canonical events adapter;
- browser watcher;
- Android observation;
- optional `aw-sync` with existing Syncthing;
- compare with existing coach-daemon/Tasker evidence.

### Exit criteria

- multi-device scenario works;
- AFK handled;
- browser evidence works;
- stale/failed AW is nonfatal;
- no raw-history model exposure;
- equivalence report identifies old components safe to demote.

## Phase 3 — Outcome engine

### Goal

Measure whether interventions cause real starts/re-entry.

### First outcome windows

For an intervention at `t0`:

```text
W1 = 0–5 min
W2 = 5–15 min
W3 = 15–30 min
```

Signals:
- aligned relevant activity begins;
- relevant activity persists;
- explicit response;
- task/session state;
- conflicting device activity;
- inactivity.

### Conservative categories

```text
not_shown
shown_no_response
dismissed
deferred
acknowledged
started
sustained_start
likely_progress
false_intervention
unknown
```

### Exit criteria

Synthetic + real traces prove:
- `Start` click alone does not imply `started`;
- sustained engagement is distinguishable;
- missing telemetry → unknown;
- false intervention can be recorded;
- outcome computation is deterministic for same evidence/policy/as-of.

## Phase 4 — Close the deterministic real loop

### Goal

Make the product useful without an LLM.

```text
TaskNotes intent
 + ActivityWatch observation
 + explicit Stuck
       ↓
Current Situation
       ↓
minimal deterministic card
       ↓
Outcome
```

Add:
- resume capsule;
- pre-positioned next action where possible;
- friction-repair trigger after repeated misses.

### Exit criteria

A real daily workflow works end to end with no model:
- current task usually known without retyping;
- aligned work stays quiet;
- Stuck produces an actionable card;
- outcome is observable.

## Phase 5 — Feature freeze + real-use trial

Run for approximately two weeks.

No architectural expansion unless fixing a defect blocking the trial.

### Primary metrics

1. **Initiation latency**
   - planned/explicit start → first relevant activity.
2. **Start rate**
   - within 5 and 10 minutes.
3. **Sustained-start rate**
   - relevant engagement sustained for chosen threshold(s).
4. **Wrong-intent rate**
   - inferred task wrong/ambiguous but treated as resolved.
5. **False-intervention rate**
   - helper interrupts valid activity.
6. **Burden**
   - proactive interventions/day;
   - dismiss/defer rate;
   - explicit "bad intervention".
7. **Help resolution**
   - explicit Stuck → useful start/repair.
8. **Sampled subjective value**
   - occasional "Did this make starting easier?" not every event.
9. **Project-level progress**
   - qualitative/structural milestone movement, not only task count.

### Guardrail

The system must not improve start metrics by creating more interruption burden than the user finds worthwhile.

## Phase 6 — One LLM provider, shadow mode

### Goal

Test whether model proposals add information/value.

Model proposes:
- blocker hypothesis;
- tiny start;
- optional wording.

Do **not** show model output initially.

Compare:
- deterministic intervention;
- shadow model candidate;
- actual observed outcome;
- human rating on sampled cases.

### Exit criterion

Only promote a model role if it improves a defined metric or meaningfully handles cases deterministic policy cannot.

## Phase 7 — Conditional model assistance

Model remains proposal-only.

Use it only for contexts where evaluation supports it.

No provider router or multi-agent system until there is a demonstrated need.

## Phase 8 — Adaptation / N-of-1 experiments

Only after enough reliable outcome data.

Possible questions:
- Which tiny-start type works best after long re-entry gaps?
- Does a resource-first card beat a motivational prompt?
- What cooldown minimizes burden without missing useful opportunities?

Prefer interpretable experimentation before machine-learned policy.

## Phase 9 — Optional capabilities

Only if evidence warrants:
- goal hierarchy dashboard;
- Promnesia integration;
- richer resume context;
- screen-memory source;
- explicit commitment devices;
- carefully designed progression/gamification.

None is required to prove the core product.

# Evaluation philosophy

## Proximal ≠ distal

A fast start can still be strategically useless.

Track levels:

```text
proximal:
  started / resumed

intermediate:
  sustained useful engagement
  task/subtask state changed

distal:
  project milestone / meaningful goal progress
```

Do not optimize one level while ignoring the next.

## Counterfactual problem

If the user started after a card, we still do not know whether the card caused it.

Initially use:
- baselines;
- within-person comparisons;
- no-intervention periods;
- sampled ratings.

Later, if burden is acceptable, micro-randomized experiments can estimate effects more rigorously.

## Feature freeze rule

Once Phase 5 begins:

> New ideas go into a parking-lot file. They do not enter the trial unless necessary for correctness, safety or usability.

This protects the project from endless architecture work.

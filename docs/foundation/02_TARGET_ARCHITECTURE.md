# 02 — Target Architecture

## 1. Architectural objective

Build the **smallest reliable closed loop** that can connect a self-chosen intention to observed behavior and useful assistance.

The architecture is intentionally not a general personal-agent platform.

## 2. Canonical ownership

One mutable fact should have one owner.

| Domain | Canonical owner | Perseverance role |
|---|---|---|
| Tasks, projects, planned dates/times, task relationships | TaskNotes / mdbase Markdown | Read/normalize; propose changes only through explicit authority |
| Explicit active work session | Perseverance session state | Own short-timescale session lifecycle |
| Ambient desktop/browser/Android activity | ActivityWatch | Read bounded canonical/aggregated activity |
| Explicit phone signals/actions (`Stuck`, `Blocked`, response buttons) | Tasker transport | Own explicit interaction edge |
| Cross-device file transport already used by project | Syncthing | Transport only; no behavioral semantics |
| Spaced-repetition state | Anki | Consume evidence where useful; do not mirror scheduling state |
| Source code | Git | Repository is system of record |
| NixOS deployment | NixOS repository | Consume/package Perseverance; not product-development source of truth |

## 3. Target data flow

```text
                  USER-OWNED PLANNING
             TaskNotes / mdbase / sessions
                         │
                 read-only adapters
                         │
                         ▼
                 DECLARED INTENT
                         │
                         │
     AMBIENT OBSERVATION │
     ActivityWatch       │
     desktop/browser     │
     Android/multi-device│
             │           │
             ▼           ▼
       normalized factual evidence
                         │
                         ▼
                 CURRENT SITUATION
            pure / deterministic / bounded
                         │
                         ├──────── explicit Stuck
                         │
                         ▼
              RECEPTIVITY / BURDEN GATE
                  ↙                  ↘
              silence          intervention candidate
                                      │
                         deterministic policy first
                                      │
                              optional LLM later
                                      │
                                      ▼
                           Tasker / Obsidian surface
                                      │
                                      ▼
                              OUTCOME EVIDENCE
                                      │
                                      ▼
                         evaluation / slow adaptation
```

## 4. Declared Intent

### Inputs

Priority is not a frozen one-dimensional precedence list. Inputs have:
- explicitness;
- specificity;
- validity interval;
- freshness;
- provenance;
- confidence.

Examples:
- active explicit session;
- linked TaskNotes timeblock;
- timed `scheduled` TaskNote;
- named unlinked timeblock;
- date-only scheduled TaskNote;
- explicit user override.

### Invariants

- `due` never establishes current execution intent by itself.
- date-only scheduling means "intended today," not "intended now."
- overlapping incompatible current commitments → ambiguity.
- a fresh, specific explicit override may supersede an older schedule.
- long-term goal priority does not silently choose the current task.
- missing data never becomes a fabricated `none`.

### Integration strategy

Use TaskNotes' **mdbase-compatible tooling**, preferably a pinned `mdbase-tasknotes` (`mtn`) read/query path, instead of implementing YAML/recurrence semantics ourselves.

Boundary:

```text
TaskNotes/mdbase details
       ↓
mtn JSON / typed read result
       ↓
Perseverance IntentCandidate
```

The rest of Perseverance should not care whether TaskNotes changes its internal metadata format later.

## 5. Observed Activity

### Preferred owner: ActivityWatch 0.14+

ActivityWatch now provides:
- canonical processed events;
- AFK handling;
- browser activity;
- Android activity;
- multi-device merging;
- local-first `aw-sync` compatible with Syncthing.

Perseverance should consume **bounded canonical/aggregated events**, not build another universal activity store.

### Tasker

Tasker remains valuable for:
- `Stuck`;
- `Blocked`;
- `Shrink`;
- `Defer`;
- response/receipt UI;
- explicit phone-side commands where a dedicated native path does not exist.

Passive app telemetry should be retired when ActivityWatch provides equivalent or better evidence.

### Optional Anki evidence

`aw-watcher-anki` can provide actual review events (card/note/deck identifiers) and may eventually be stronger evidence of studying than "Anki opened." Evaluate compatibility before adoption; it is a community component, not a foundational dependency.

## 6. Current Situation

Current Situation remains an **internal recomputable projection**, not a public protocol and not another database.

Suggested conceptual structure:

```text
CurrentSituation
  as_of
  policy_revision

  declared_intent
    resolution
    candidates
    selected_if_unambiguous
    freshness
    provenance

  observations
    activity
    devices
    explicit_signals
    freshness

  activity_relation
    aligned
    likely_diverged
    ambiguous
    not_applicable
    confidence
    evidence

  warnings
```

Do not add intervention policy to this object. State estimation and action selection are different responsibilities.

## 7. Receptivity / burden

This layer answers:

> Even if there is a useful intervention, should it be delivered now?

Candidate variables:
- explicit help request;
- active aligned deep-work block;
- recent interventions;
- dismiss/snooze history;
- quiet hours;
- current AFK/transition state;
- confidence in mismatch;
- intervention type/cost.

No psychological label is required.

## 8. Intervention policy

Start deterministic.

Inputs:
- Current Situation;
- explicit request;
- recent intervention history;
- small task/session context.

Outputs:
- silence;
- pre-positioned resource;
- recenter;
- tiny start;
- blocker question;
- plan repair;
- defer/recovery.

Only later does a model propose wording/blocker/tiny-start alternatives.

Model boundary:

```text
bounded semantic context
       ↓
model proposes
       ↓
strict validation
       ↓
ordinary code decides lifecycle/authority
```

## 9. Outcome evaluator

Outcome is its own projection.

A useful first version should distinguish:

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

Evidence windows might include:
- 0–5 minutes;
- 5–15 minutes;
- 15–30 minutes.

Do not pretend these are equivalent to goal completion.

Outcome evidence may conflict. Preserve `unknown`.

## 10. Resume capsule

A high-value new primitive:

```text
ResumeCapsule
  task/session id
  last meaningful state
  next obvious action
  relevant resource pointer(s)
  timestamp
  confidence/provenance
```

Purpose: reduce **re-entry cost**, which is distinct from first-start cost.

Creation should be cheap:
- deterministic when explicit session/task state provides enough information;
- optional model summary only when bounded evidence makes it genuinely better.

The resume capsule should be surfaced on return, not become a diary.

## 11. Pre-positioning

Choice architecture can reduce option-related effort.

Before a known work block, the system may **prepare**:
- exact note;
- exact URL;
- last code file/test command;
- next-action capsule.

Default is preparation/surfacing, not autonomous launching or editing. Higher authority requires explicit user opt-in.

## 12. Data minimization

Layered privacy boundary:

```text
raw source data
(ActivityWatch / TaskNotes / Anki)
        ↓ local
bounded normalized evidence
        ↓ local
Current Situation / Outcome
        ↓
allowlisted intervention context
        ↓ only if enabled
model provider
```

Models should never receive raw ActivityWatch history by default.

## 13. Components to retire or demote

When replacements are proven:

- `coach-daemon` coarse app/title authority → retire/demote;
- custom browser bridge → do not build;
- custom TaskNotes parser → do not build;
- Tasker passive app telemetry → demote;
- raw TaskNotes context reader → fallback/debug only;
- context-hub ActivityWatch snapshot → replace with canonical-event adapter.

Do this incrementally, with equivalence tests. Do not delete old paths merely because the target architecture is cleaner.

## 14. Things explicitly not needed now

- generic event bus framework;
- plugin/provider SDK;
- autonomous scheduler;
- vector database;
- personal knowledge graph;
- LLM memory subsystem;
- multi-agent controller;
- screen/audio recording as a core sensor;
- reinforcement learning;
- automatic goal prioritization.

Extract generic interfaces only after a second real implementation proves the abstraction.

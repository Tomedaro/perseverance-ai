# 00 — Product Charter

## 1. Problem

The hard problem is usually not generating more advice or more tasks. It is the gap between:

```text
"I intend to do X"
        and
"I am actually beginning / continuing X"
```

That gap can arise from ambiguity, activation cost, task aversiveness, distraction, depleted capacity, interruption, poor planning, hidden blockers, loss of context, or a goal that should itself be revised.

A useful system must not assume all failures have the same cause.

## 2. Mission

Perseverance AI exists to **increase meaningful progress toward self-endorsed goals while minimizing the cognitive and attentional cost of managing the system itself**.

Its ideal success condition is not "the user spends more time in Perseverance AI." It is:

> the user spends more time doing the things they actually meant to do, with less friction and less need for the helper over time.

## 3. North-star objective

The system optimizes a vector, not a single proxy:

```text
meaningful goal progress
+ lower initiation/re-entry latency
+ sustained useful engagement
+ correct recovery after disruption
+ preserved autonomy
- intervention burden
- false interventions
- tracking burden
- planning bureaucracy
```

Do not collapse this into "tasks completed" or "minutes productive." Both can be Goodharted.

## 4. Product thesis

The core hypothesis is:

> If the system can reliably know the user's currently declared intention, observe enough factual activity to detect important intention–action gaps, respect receptivity, and reduce the next unit of friction with a minimal intervention, then intended action should begin more reliably and recover more quickly after disruption.

The project should be judged experimentally against this claim.

## 5. Principles

### P1 — User goals are authoritative

The system may:
- surface inconsistencies;
- ask whether a goal is still wanted;
- propose decomposition, rescheduling, parking, or abandonment.

It may not silently choose a different life priority or turn inferred preferences into commitments.

### P2 — Capture is not commitment

A captured task merely exists.

```text
unscheduled task
    = candidate / backlog

scheduled date
    = intended on that day

scheduled time or timeblock
    = bounded current-intent candidate

explicit active session
    = strongest short-timescale explicit commitment
```

Planning precision is progressive, not mandatory.

### P3 — Schedule is a forecast, not a moral contract

A missed block is evidence. It is not a failure label and must not be silently rewritten away.

The system may offer:
- resume;
- shrink;
- reschedule;
- reconsider;
- drop/park.

### P4 — Observation is not interpretation

Examples:

```text
Firefox active                     → observation
GitHub/activitywatch page active   → richer observation
"procrastinating"                  → interpretation
"avoiding work because anxious"    → psychological hypothesis
```

Low-level stores record facts. Higher layers may form bounded hypotheses with uncertainty.

### P5 — Mismatch is not permission to interrupt

Separate:
1. whether observed activity seems aligned with intent;
2. whether an intervention is useful;
3. whether the user is receptive to this intervention now.

An explicit `Stuck` request bypasses passive interruption suppression because the user has asked for help.

### P6 — Minimum effective intervention

Default intervention ladder:

```text
0  silence
1  surface the prepared next action / resource
2  gentle recentering
3  tiny start
4  ask one blocker question
5  shrink / repair / reschedule the plan
6  recovery/rest suggestion when evidence supports it
7  explicit commitment mechanism — opt-in only
```

Do not escalate automatically merely because the user ignored a previous prompt.

### P7 — Reduce friction before increasing motivation talk

Prefer:
- pre-position the correct document;
- recover the last context;
- present one next physical action;
- reduce choices;
- preserve session state;
- remove unnecessary metadata entry.

Use explanations and motivational language only when they solve the actual blocker.

### P8 — Outcome evidence before personalization

The system cannot learn useful intervention policy until it can distinguish:
- card shown;
- clicked;
- task actually started;
- start sustained;
- task resumed after interruption;
- false intervention;
- outcome unknown.

A `Start` button is not success.

### P9 — Quietness is a feature

Aligned work should normally produce no intervention.

As the user and system improve, the system may become less visible. "Happy abandonment" of unnecessary tracking/intervention can be success.

### P10 — Local-first and data-minimizing

Raw activity should remain in its source system when possible.

The core should consume bounded semantic projections. Models receive less data than deterministic local code.

## 6. Three operating speeds

### Fast path — seconds

For capture and acute friction:
- capture idea/task;
- `Stuck`;
- `Blocked`;
- resume previous work;
- accept/reject a tiny-start card.

Target: zero or one deliberate interaction before returning to real work.

### Normal path — minutes

For execution:
- choose a small number of current commitments;
- optionally place time bounds;
- start/resume session;
- work;
- preserve a resume capsule on exit.

### Slow path — weekly / milestone-level

For strategy:
- inspect projects/goals;
- detect repeated misses/conflicts;
- decide continue / reshape / park / drop;
- reconcile commitments with available capacity;
- review whether the helper itself is useful.

Do not force slow-path reflection into every task.

## 7. Goal hierarchy

Use an optional graph, not mandatory bureaucracy:

```text
values / life directions
        ↓
goals
        ↓
projects / outcomes
        ↓
tasks / next actions
        ↓
sessions / timeblocks
```

Links should be added when useful. Tiny tasks need not carry a complete hierarchy.

Repeated failure should sometimes propagate **upward**:
- Is the next action badly formed?
- Is the project plan unrealistic?
- Does the goal conflict with another commitment?
- Is the goal still wanted?

The answer must not always be "try harder."

## 8. Explicit non-goals

The core is not:
- an autonomous life optimizer;
- a second mutable task database;
- a social-media-style engagement product;
- a surveillance archive;
- a general autonomous agent;
- a psychological diagnostic system;
- a universal RAG layer over every personal file;
- a multi-agent playground;
- a streak engine;
- a system that rewards interaction with itself.

## 9. Product kill criteria

A subsystem should be removed or demoted if, after a reasonable real-use trial, it:
- creates more maintenance than behavioral benefit;
- requires repeated manual data entry that is not used;
- causes frequent false interventions;
- duplicates a stronger upstream source;
- cannot be tested against a meaningful user outcome;
- mainly exists because it is technically interesting.

This principle is as important as feature development.

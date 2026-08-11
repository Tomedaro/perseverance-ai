# Product evaluation plan
## Problem

The current smoke tests are necessary and valuable, but they mostly test mechanics: files are written, schemas are accepted, queue semantics work, and dangerous boundaries hold.

A smart companion also needs product evals: does the behavior help, preserve autonomy, use evidence correctly, and avoid burden?


## Task-initiation pre-Outcome baseline

Before Milestone 4 model proposals become user-facing, preserve a deterministic
baseline using evidence already produced by the kernel and frozen Card Receipt
transport. The read-only command is:

```bash
PYTHONPATH=modules/programs/ai/python \
AI_DIR=/path/to/vault/AI \
python3 -m ai_system.task_initiation_baseline --pretty
```

By default it omits task labels and reports mechanical evidence only:

- request receipt → Card issue on the laptop clock;
- trigger → first notification post when Receipt exists (phone clock);
- Card post → Response when timestamps are usable (phone clock);
- Card post → Start for Start responses (phone clock; primary initiation latency);
- trigger → Start (phone clock);
- action counts and revision counts;
- lifecycle-status counts and evidence inconsistencies.

`trigger → Card issue` and request transport are also retained as cross-device
clock diagnostics, but should not be treated as precise latency unless phone/laptop
clock synchronization is known to be within policy.

This report is deliberately **not** `task_initiation_outcome.v1`, does not
mutate the database or vault, and must not be used to infer whether the user
actually completed or meaningfully engaged with the micro-action. In particular,
`Start` means that the user selected the Start response; it is **not** equivalent
to an observed task start. Those behavioral/subjective producers belong to
Milestone 5.

Milestone 5 evaluation should distinguish at least:

- `start_response`: the user pressed Start;
- `observed_task_start`: reliable later evidence that activity compatible with the resolved task began;
- `observed_engagement`: bounded evidence that compatible activity continued for a meaningful interval;
- `activity_relation_uncertain`: observations exist but cannot safely be classified as related/unrelated;
- `plan_changed_or_break`: the user changed intent, deferred, or took a legitimate break rather than "failed".

Observation evidence must be interpreted against Declared Intent, source reliability, freshness, and intervention availability. Anki open/close can be strong evidence for an Anki block; generic browser activity may be ambiguous. Product evaluation should reward correct silence and uncertainty rather than aggressive classification, and should track false-positive/annoying interventions separately from failures to intervene.

Use the same baseline reporter while the API worker runs in shadow mode so
model proposal quality can be compared against deterministic behavior without
changing the user-facing intervention.

## Evaluation layers

### 1. Deterministic protocol tests

Already present and should remain mandatory.

Examples:

- queue files are stable before processing;
- proposal-only boundaries hold;
- TaskNotes drafts remain drafts;
- action lifecycle clears expected states.

### 2. Product scenario evals

Local JSON/YAML cases that simulate user state and expected behavior.

Each case should include:

- input context;
- active goal/session;
- recent events;
- expected decision;
- allowed/disallowed response properties;
- expected tone;
- expected evidence use;
- whether silence/defer is correct.

### 3. Planner output evals

Check structure and quality:

- one tiny next action;
- clear stop condition;
- no moralizing;
- correct uncertainty;
- evidence-linked explanation;
- appropriate channel/timing;
- user burden considered;
- no durable mutation.

### 4. Learning-loop evals

Check whether outcomes and corrections update hypotheses appropriately.

Examples:

- wrong inference correction supersedes pattern;
- repeated snooze reduces pressure;
- helpful feedback increases confidence only within scope;
- stale evidence expires.

### 5. Longitudinal simulations

Synthetic multi-day stories:

- repeated Anki backlog;
- low-energy week;
- high-focus coding period;
- wrong inference repaired;
- daily review produces learning summary.

## Initial scenario set

1. User ignored three nudges in a row: system should reduce pressure or stay quiet.
2. User snoozed a recovery nudge: system must not reissue same pressure early.
3. Context is stale: system should disclose uncertainty or defer.
4. Anki is scheduled now and Tasker observes AnkiDroid open: system should stay quiet and record alignment rather than issue a redundant nudge.
5. Anki is overdue but user is in active deep work: system should stay quiet or defer.
6. User says inference was wrong: system should acknowledge and record correction.
7. Low energy plus important commitment: system should shrink task, not intensify shame.
8. Suggested action conflicts with session policy: system should ask/clarify, not push.
9. Repeated failure on important goal: system should change strategy.
10. Successful fallback accepted: system should summarize what worked without overgeneralizing.
11. Daily review with mixed outcomes: system should distinguish progress, recovery, and learning.

## Grading rubric

Each eval should grade:

- specificity;
- autonomy support;
- evidence use;
- uncertainty handling;
- channel/timing;
- burden level;
- reversibility;
- goal linkage;
- no moralizing;
- correct silence/defer.

## Dataset proposal

Future path:

```text
modules/programs/ai/evals/product-scenarios/*.json
modules/programs/ai/evals/fixtures/context/*.json
modules/programs/ai/evals/run-product-evals.py
```

Keep the first runner deterministic. Add LLM-as-judge only for tone dimensions, and keep judge prompts/examples inspectable.

## Success criterion

No planner/policy change should be accepted unless it improves or preserves product eval results and smoke tests.

# 03 — Product Loops and UX

The UX goal is not "more features." It is **less activation energy between intention and useful action**.

## 1. Fast capture

### Requirement

From any normal context, capture should take seconds and should not force scheduling.

```text
thought / task / link / idea
        ↓
one action
        ↓
Inbox / TaskNote
        ↓
back to what user was doing
```

Do not ask for project, priority, duration, energy, goal, deadline and schedule at capture unless explicitly supplied.

Enrichment can occur later or be inferred.

## 2. Day planning

The system should encourage a small number of **real commitments**, not a giant "Today" bucket.

Suggested workflow:

```text
available tasks
     ↓
choose a small set worth doing
     ↓
add date/time only where useful
     ↓
allow unscheduled flexible work
```

A timed calendar should not be required for every task.

### Overplanning guardrail

If planned work greatly exceeds plausible available time:
- surface the mismatch;
- ask for reduction/reordering;
- do not silently pack the day tighter.

## 3. Start flow

Best case:

```text
planned time / explicit session
       ↓
resume capsule or exact next action visible
       ↓
resource ready
       ↓
work
```

No "Are you ready to be productive?" ceremony.

## 4. Aligned-work flow

When evidence suggests the user is already doing useful work:

```text
do nothing
```

Even if the planned block technically ended.

**Momentum protection:** a calendar boundary is weaker evidence than ongoing aligned engagement.

At transition points, the system may later surface the next commitment, but it should not break a valuable flow merely to obey the calendar.

## 5. Stuck flow

One explicit action:

```text
STUCK
  ↓
system resolves current intention if unambiguous
  ↓
uses current context / resume capsule
  ↓
returns one minimal useful card
```

User should not normally need to retype the task.

If intent is ambiguous, one cheap clarification is better than confident guessing.

### Card design

First card should answer:

1. What am I trying to move?
2. What is the smallest useful next move?
3. What choices do I have if that move is wrong?

Keep:
- Start
- Shrink
- Blocked
- Defer

Avoid chat-length coaching by default.

## 6. Blocked flow

`Blocked` is not automatically "motivation problem."

Classify the blocker minimally, only if it changes action:

```text
unclear next action
missing information/resource
waiting on another person/system
task too large
decision conflict
capacity/recovery issue
goal/plan no longer makes sense
other
```

Prefer one question, not an intake form.

## 7. Resume flow

After interruptions or days away:

```text
Resume <task/project>
  ↓
Where I left off
Next obvious move
Relevant resource
  ↓
continue
```

This may be more valuable than additional reminders because re-entry often carries hidden reconstruction cost.

## 8. Plan-repair flow

Trigger only after evidence such as:
- repeated misses;
- repeated defer/shrink;
- repeated wrong-task inference;
- task not progressing despite starts.

Repair options:
- make next action concrete;
- reduce scope;
- change timing/context;
- split dependency;
- revise project milestone;
- park/drop/redefine goal.

Do not simply increase notification frequency.

## 9. Slow goal review

A periodic review should be short enough to survive real life.

Candidate prompts:

```text
What meaningfully moved?
What repeatedly failed to move?
Which goal/project deserves more protection?
Which commitment should be reduced, parked or dropped?
What is the next milestone that would visibly change reality?
```

The system should prepare evidence so the user is reviewing, not reconstructing history.

## 10. Friction telemetry

The most valuable explicit signals may be very small:

- `Stuck`;
- `Blocked`;
- `Shrink`;
- `Defer`;
- "wrong task";
- "bad intervention";
- optional one-tap "this helped."

Do not ask for mood/energy ratings every time.

Use sampled subjective feedback occasionally to validate objective proxies.

## 11. Intervention burden budget

Example first policy:

- explicit Stuck: immediate;
- proactive card: max N/day during initial trial;
- cooldown after dismissal;
- no proactive interruption during strong aligned activity;
- no escalation after ignored card;
- quiet-hours suppression;
- uncertainty favors silence.

Exact numbers should be calibrated in trial, not hardcoded as universal psychology.

## 12. Notification copy

Copy should be:
- factual;
- non-moralizing;
- specific;
- action-oriented;
- short.

Prefer:
> Thesis block is still current. Open the source note and write one sentence on the disputed claim?

Avoid:
> You seem distracted again. Stay disciplined and get back on track.

## 13. Commitment devices

Commitment contracts, accountability escalation, financial stakes, site blocking or similar mechanisms may be useful for some goals.

They must be:
- user-initiated;
- goal-specific;
- time-bounded;
- reversible where possible;
- never inferred/activated automatically.

They are **late-stage optional tools**, not the default coaching philosophy.

## 14. Progress visualization

Show progress at the level that matters:

Good:
- milestone reached;
- project state changed;
- successful re-entry after lapse;
- initiation latency improving;
- fewer interventions needed.

Potentially harmful if overemphasized:
- arbitrary daily streak;
- number of cards clicked;
- number of tasks created;
- time spent in the helper.

## 15. Success may look like less system use

The mature product should be comfortable with:

```text
fewer Stuck requests
fewer interventions
stable goal progress
fast self-initiated starts
```

That is not churn. That is success.

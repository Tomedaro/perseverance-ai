# 01 — Behavioral Foundation

This document translates behavioral science into **product constraints**, not psychological diagnoses.

Evidence is heterogeneous across domains. Effect sizes below should guide design priorities, not be treated as guarantees for one individual.

## 1. Core evidence → design rules

| Evidence | What it supports | Product rule |
|---|---|---|
| Progress-monitoring meta-analysis: 138 studies, N=19,951; monitoring interventions improved goal attainment | Feedback loops matter | Capture objective progress/outcomes where cheap; review at useful intervals |
| Implementation-intention meta-analysis: 642 tests; effects varied roughly d=.27–.66; contingent if–then format, motivation and rehearsal mattered | Concrete cue→action plans can close intention–action gaps | Offer implementation plans selectively for meaningful or repeatedly missed actions |
| MCII meta-analysis: 21 studies / 24 effects / N=15,907; small–medium effect, publication-bias caveat | Obstacle→response planning can help | Use as a repair tool, not mandatory ceremony |
| Self-concordance review/meta-analysis: 77 studies / 978 effects | Goal quality/autonomy relates to effort, attainment and well-being | Preserve goal ownership; periodic "is this still worth pursuing?" review |
| Goal-adjustment meta-analysis: 235 studies / 1,421 effects | Disengagement, re-engagement and flexibility matter | Repeated failure can trigger revise/park/drop, not pressure escalation |
| Procrastination longitudinal evidence | Intention–action gaps, temporal distance, temptation proximity, attention/energy/automaticity matter | Bring next action close; reduce activation cost; don't infer lack of intention |
| Choice-architecture meta-analysis: >200 studies / 455 effects / N>2.1m; decision structure and effort changes often stronger than information-only nudges | Friction and defaults matter | Prefer environmental/action preparation over motivational essays |
| JITAI review/framework | Need/opportunity and receptivity are distinct; excess intervention creates burden/fatigue/habituation | Separate mismatch from intervention permission; maintain an attention budget |
| Personal-informatics "lived" model | Tracking lapses, resumption, burden and tool switching are normal | Passive capture where possible; tracking gaps are not failures; support easy resumption |
| Micro-break meta-analysis | Small benefits for vigor/fatigue; performance effect mixed | Do not spam break reminders; make recovery contextual |
| Interruption literature / JITAI receptivity | Interruptions can impose switching/resumption costs | Protect aligned deep work; default to silence under uncertainty |

## 2. The behavioral model used by the product

Do not model the user as a scalar "motivation score."

For a concrete intended action, useful state dimensions include:

```text
INTENTION
- what is explicitly intended?
- how current/specific is it?
- how confident are we?

ACTION READINESS
- is the next action concrete?
- are required resources available?
- is there a known blocker?
- is this a re-entry after interruption?

OBSERVED ACTIVITY
- what factual activity is happening?
- on which device?
- how fresh is the evidence?

RELATION
- aligned / likely diverged / ambiguous / not applicable

RECEPTIVITY
- can the user make use of this intervention now?
- has the system interrupted recently?
- is the current activity already valuable/deep?
- was help explicitly requested?

OUTCOME
- did action start?
- was it sustained?
- did project-level progress occur?
- is evidence conflicting/unknown?
```

No single dimension should silently stand in for another.

## 3. Intervention design

### 3.1 First ask: can friction be removed without messaging?

Examples:
- prepare the relevant file/link;
- restore the last cursor/note/context;
- show the next already-decided action;
- reduce a five-option choice to the relevant one;
- restore a resume capsule.

This is preferable to another notification when the obstacle is mechanical.

### 3.2 Tiny starts are tools, not doctrine

A tiny start is useful when task activation is the bottleneck.

It should be:
- physically executable;
- ≤ about 10 minutes by default;
- meaningfully connected to the real task;
- smaller without becoming fake/busywork.

Bad:
> Work on thesis for five minutes.

Better:
> Open the TIME September 1970 source and write one sentence explaining what the reader backlash actually objected to.

### 3.3 Implementation intentions selectively

Good trigger:
- important action;
- known cue;
- repeated miss;
- user actually endorses the goal.

Example:
> If I finish breakfast and the laptop is open, then I open the thesis note and work on the first unresolved source question before opening news/social media.

Do not turn every task into an if–then form.

### 3.4 Friction repair after repeated misses

Repeated misses are information.

Escalation sequence should be closer to:

```text
same task missed repeatedly
        ↓
inspect task formulation / context / timing / blocker
        ↓
shrink or change environment
        ↓
repair project plan if needed
        ↓
question goal/commitment if pattern persists
```

not:

```text
missed → reminder → louder reminder → guilt
```

## 4. Receptivity and attention budget

Create a deterministic intervention budget before trying to learn one.

Possible policy dimensions:
- explicit `Stuck` request → always eligible;
- active aligned work → proactive intervention suppressed;
- very recent intervention → cooldown;
- sleep/quiet hours → suppress except explicit request;
- repeated dismissals → back off;
- uncertain mismatch → silence;
- likely divergence + low interruption cost → eligible.

Receptivity is intervention-specific. A one-tap recenter may be acceptable when a reflective coaching conversation is not.

## 5. Goal health and strategic review

A slow-path review should examine:

```text
goal still wanted?
progress visible?
next project milestone clear?
repeated friction pattern?
conflict with another goal?
capacity mismatch?
should this be:
  continue / simplify / defer / park / drop / replace?
```

Do not equate disengagement from a bad goal with failure.

## 6. Manual-input friction budget

Every recurring field must answer:

> Which downstream decision changes because the user entered this?

If no concrete decision changes, remove the field.

Prefer:
1. derived/passive information;
2. existing TaskNotes fields;
3. one-tap explicit feedback;
4. sampled questions;
5. free-form reflective input only when needed.

Avoid daily questionnaires.

## 7. Progression and gamification

Progression may be added later, but only under strict rules.

Reward:
- meaningful project milestones;
- consistency of desired real-world behavior;
- deliberate practice;
- recovery after lapse;
- difficult but useful starts.

Do **not** reward:
- opening Perseverance AI;
- clicking notifications;
- maintaining arbitrary streaks at the cost of good judgment;
- creating more tasks/metadata.

A broken streak should never erase accumulated progress.

## 8. Experimental stance

Personalization should begin with interpretable rules and N-of-1 measurement.

Later, if data volume and usefulness justify it:
- compare intervention options within similar contexts;
- use randomized/no-intervention opportunities sparingly;
- estimate proximal effects;
- keep distal goal progress as a guardrail.

Do not deploy a reinforcement learner merely because the data stream exists.

## References

- Harkin B, et al. *Does Monitoring Goal Progress Promote Goal Attainment?* Psychological Bulletin (2016). https://pubmed.ncbi.nlm.nih.gov/26479070/
- Sheeran P, et al. *The when and how of planning: Meta-analysis of the scope and components of implementation intentions in 642 tests* (2024). https://doi.org/10.1080/10463283.2024.2334563
- Wang G, Wang Y, Gai X. *Mental Contrasting With Implementation Intentions* meta-analysis (2021). https://pmc.ncbi.nlm.nih.gov/articles/PMC8149892/
- Self-concordance systematic review/meta-analysis (2025). DOI: 10.1037/mot0000366
- Goal adjustment meta-analysis (2025). https://pubmed.ncbi.nlm.nih.gov/41233533/
- Steel P, et al. *Examining Procrastination Across Multiple Goal Stages* (2018). https://pubmed.ncbi.nlm.nih.gov/29666590/
- Mertens S, et al. *The effectiveness of nudging* (PNAS, 2022). https://pmc.ncbi.nlm.nih.gov/articles/PMC8740589/
- Nahum-Shani I, et al. JITAI framework/reviews. https://pmc.ncbi.nlm.nih.gov/articles/PMC4732268/ and https://pmc.ncbi.nlm.nih.gov/articles/PMC13217361/
- Epstein DA, et al. *A Lived Informatics Model of Personal Informatics*. https://pmc.ncbi.nlm.nih.gov/articles/PMC12435389/
- Albulescu P, et al. *Micro-breaks* meta-analysis. https://pubmed.ncbi.nlm.nih.gov/36044424/

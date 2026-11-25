# Perseverance AI — Executive Architecture Memo

## Decision

Resume the project as a **closed-loop behavioral execution system**, not as a broad personal-agent platform.

The project has already invested heavily in reliable task-initiation transport and a sound `Current Situation` foundation. The next work should reduce custom infrastructure and prove behavioral value.

## The system we want

```text
TaskNotes/mdbase planning
          ↓
     Declared Intent
          │
ActivityWatch canonical multi-device activity
          ↓
     Observations
          │
          └────→ Current Situation
                        ↓
              receptivity/burden gate
                   ↙          ↘
               silence     minimum help
                                ↓
                          Tasker surface
                                ↓
                         Outcome evidence
                                ↓
                      periodic plan/goal repair
```

## Strategic corrections

1. **Move product development to `~/perseverance-ai`.**
2. **Adopt TaskNotes/mdbase tooling instead of custom task parsing.**
3. **Adopt ActivityWatch canonical events instead of growing custom passive telemetry.**
4. **Keep Tasker for explicit, low-friction phone interactions.**
5. **Build Outcome before user-visible LLM intervention generation.**
6. **Run a feature-frozen real-use trial before broadening architecture.**
7. **Use models to simplify and test, not to expand authority.**

## Product experience

Three speeds:

```text
FAST
capture / Stuck / Blocked / Resume

NORMAL
choose commitments / optional timebox / focused session

SLOW
goal/project review / plan repair / park-drop-reengage
```

Strong additions:
- **resume capsule** to reduce re-entry reconstruction;
- **pre-positioning** of the exact resource/next action;
- **momentum protection** while aligned work is flowing;
- **friction repair** instead of reminder escalation;
- explicit recognition that a missed/repeatedly deferred goal may need revision rather than more pressure.

## Build order

```text
0. Extract repo + re-baseline current upstream/live state
1. TaskNotes v5/mtn Declared Intent adapter
2. ActivityWatch 0.14 canonical Observation adapter
3. Outcome engine
4. Deterministic closed loop + resume/pre-positioning
5. Two-week feature-frozen real-use trial
6. One LLM provider in shadow mode
7. Conditional model assistance only if evidence supports it
8. Adaptation/experiments later
```

## Stop building now

Do not add:
- multi-agent orchestration;
- universal RAG/vector DB;
- autonomous prioritization;
- custom browser watcher;
- custom TaskNotes recurrence/parser;
- generic event bus/provider framework;
- screen/audio lifelogging as a dependency;
- gamification;
- automatic commitment devices.

None is required to answer the product's core question:

> Does this system reliably make self-chosen action easier to begin, resume and sustain without becoming another burden?

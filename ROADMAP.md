# Roadmap

This is the active sequence, not a statement of implemented behavior.
The detailed product gates live in [foundation 05](docs/foundation/05_ROADMAP_AND_EVALUATION.md).
[ADR 0009](docs/adr/0009-standalone-foundation.md) supersedes conflicting sequencing in the inherited roadmap and ADR 0008.

## Current migration gates

1. **Exact history extraction — complete.** Independent repository; exact source-subtree identity; original source unchanged. See [current state](CURRENT_STATE.md).
2. **Foundation adoption — complete in this documentation unit.** Scope and acceptance: [change 0000](changes/0000-foundation-adoption/SPEC.md); [verification evidence](changes/0000-foundation-adoption/EVIDENCE.md).
3. **Read-only re-baseline — inventoried with blockers.** [Evidence](changes/0001-rebaseline/EVIDENCE.md) separates current metadata from historical deployment and unknown interfaces.
4. **Standalone development portability — complete, x86_64 offline acceptance passed.** [Change 0002](changes/0002-standalone-portability/SPEC.md) pins the environment and retargets existing runners/tests/checks, preserving offline coverage without the NixOS checkout. [Acceptance evidence](changes/0002-standalone-portability/EVIDENCE.md) records commands, results, and limits.
5. **Pinned NixOS consumption — later, separately approved deployment.** Explicit service selection, generated-unit/path review, build and live acceptance, state-compatible rollback. Keep embedded code until this is proven; remove it only in a separate change.

TaskNotes was reported updated and its manifest was observed at 5.0.5. That does not establish vault migration completeness, mdbase format, or `mtn` compatibility; those remain re-baseline questions.

Read-only inventory may finish with explicit portability/external blockers. Resolving them requires a new approved spec, not silent expansion of change 0001.

## Product sequence after re-baseline and development readiness

| Phase | Goal | Gate reference |
| --- | --- | --- |
| 1 | Declared Intent adapter — **complete**; offline and live read-only acceptance passed | [Change 0003](changes/0003-declared-intent/SPEC.md), [0004 discovery fix](changes/0004-task-discovery/EVIDENCE.md) |
| 2 | ActivityWatch observations — **in progress**: installed, read-only desktop adapter accepted live; relation classification, Android and legacy retirement remain | [0005 install](changes/0005-activitywatch-install/EVIDENCE.md), [0006 adapter](changes/0006-activitywatch-observation/EVIDENCE.md) |
| 2b | Planning v0: goals conversation and daily planning (Codex or Claude), proposal-only, user-accepted writes — **in use**; goals note accepted live; first planner-created task accepted 2026-12-14 after change 0012; fixed-time morning/evening reminders added; launcher pinned so Super+I and reminders no longer build at launch | [ADR 0010](docs/adr/0010-planning-assistance-before-outcome.md), [Change 0007](changes/0007-planning-v0/EVIDENCE.md), [Change 0008](changes/0008-planning-reminders/SPEC.md), [Change 0009](changes/0009-pinned-launcher/SPEC.md), [Change 0012](changes/0012-planner-friction/EVIDENCE.md) |
| 2c | Read-only Today navigation (design units 9.1–9.2) plus Start kits: local window that opens the planned TaskNote, one user-chosen note, or a user-approved kit on a fresh workspace; no model calls from the window, no vault writes, no notifications beyond the Start hint — **in use**: 9.1 accepted live; 9.2 Super+I opens it, Plan / Ctrl+P hands over to the planner; Start kits implemented, live check pending | [ADR 0011](docs/adr/0011-navigation-before-outcome.md), [ADR 0012](docs/adr/0012-start-kits.md), [design](docs/design/2026-12-12/Perseverance-Engineering.md), [Change 0010](changes/0010-today-view/EVIDENCE.md), [Change 0011](changes/0011-today-shortcut/EVIDENCE.md), [Change 0013](changes/0013-start-kits/EVIDENCE.md) |
| 2d | Home panel (ADR 0013): one resident Quickshell panel in Amber Cathode on Super+I, replacing the GTK window — Now and Today, loose ends by available time, goals with recency from TaskNotes completions and the user's own milestones, Start and Open, local Let go; no vault writes — **implemented**, live check pending after rebuild. Next under ADR 0013: writes (own ADR), planning in the panel, the bar item | [ADR 0013](docs/adr/0013-quickshell-home.md), [Change 0014](changes/0014-home-panel/EVIDENCE.md) |
| 3 | Deterministic Outcome projection | Foundation 05, Phase 3 |
| 4 | Deterministic closed loop, receptivity, resume capsule, resource preparation | Foundation 05, Phase 4 |
| 5 | Approximately two-week feature-frozen real-use trial | Foundation 05, Phase 5 |
| 6 | One model provider in shadow mode | Foundation 05, Phase 6 |
| 7 | Conditional visible model assistance, only if supported by evidence | Foundation 05, Phase 7 |
| 8–9 | Adaptation and optional capabilities only if justified | Foundation 05, Phases 8–9 |

## Continuing constraints

- Goals remain user-owned; intent resolution is not automatic prioritization.
- Due-only/date-only fields are not current-now intent; overlaps and missing data preserve ambiguity.
- Observation is factual; Current Situation does not own interruption permission.
- Aligned work stays quiet; explicit Stuck is a request for help.
- Start/Receipt/button evidence is not proof of an observed start or sustained progress.
- Raw telemetry is not model context by default; deterministic code owns lifecycle and authority.
- No custom recurrence engine, general event bus, multi-agent system, universal RAG, or lifelogging dependency.
- Retire legacy sensors only after replacement evidence and compatibility are proven.

Each unit needs its own approved scope, verification, evidence, and review. Completion never authorizes automatic continuation into the next phase.

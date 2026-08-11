# Open Questions

This file tracks unresolved questions that materially affect architecture, safety, or roadmap order. It is not a task list. Promote resolved decisions to ADRs or `workflow/DECISIONS.md`.

## Blocking architecture questions for the first loop

None.

ADR 0008 and subsequent accepted decisions establish:

- a deterministic laptop-side kernel owns the first-loop lifecycle;
- the first product loop addresses inability to start a task the user already declared, whether explicit or deterministically resolvable from fresh user-owned planning state;
- Tasker/Syncthing is the first interaction transport adapter;
- one API provider is used first behind a narrow adapter;
- context begins with a local allowlist;
- the newer Obsidian proposal chain is canonical for future durable proposals;
- real TaskNotes apply is deferred;
- the older Ollama planner is legacy/specialist rather than the canonical kernel;
- Card Receipt v1 is frozen as one successful notification-post occurrence for the current single-phone surface; the earliest valid occurrence is first-known presentation evidence;
- deterministic baseline + provider shadow mode precede user-facing model proposals.

## Non-blocking implementation selections

These choices should be made during the corresponding roadmap milestone and recorded when selected. They do not reopen ADR 0008 unless they change its boundaries:

1. What exact Milestone-4 precedence, freshness, timezone/overlap, and ambiguity rules resolve explicit/session/interaction-time/scheduled intent without letting stale plans override fresher user intent?
2. What source-specific freshness/reliability rules normalize Tasker, ActivityWatch, Anki, and optional browser evidence, and which ambiguous semantic relations may later use a bounded classifier rather than hard-coded domain labels?
3. Which first API provider/model satisfies structured-output, latency, cost, reliability, and privacy requirements?
4. What exact request/token/latency/retry/cost budgets should the first provider use, and what shadow-eval threshold justifies enabling model proposals over the deterministic baseline?
5. Which producers supply micro-action completion, ten-minute engagement, subjective friction, wrong-task, and privacy-correction evidence in Milestone 5? Evidence precedence, finalization timing, retention, and report consumers must be decided before a stable Outcome schema exists.
6. What trial thresholds justify retaining, redesigning, or stopping the loop after the initial real-use period?

## Pre-trial transport hardening

These are operational gates before Milestone 6, not architecture blockers for Milestone 4:

- exact no-edit Tasker export normalization for `1.1.2-observable`;
- live Shrink/Blocked/Defer callback evidence;
- offline response retention and reconnect ordering;
- Tasker-process restart and Android reboot/storage-ready recovery;
- local expiry presentation cleanup and response acceptance/rejection feedback;
- bounded multi-Card response suppression;
- Tasker-side input bounds and post-dialog expiry checks;
- retention/pruning for synchronized transport archives.

## Clock synchronization

The core live path produced phone/laptop timestamps consistent with the current skew policy, so clock uncertainty no longer blocks Milestone 4. Clock drift remains a pre-trial reliability concern: if target-device drift exceeds the configured allowance (currently 300 seconds), adjust the runtime policy or synchronization mechanism before Milestone 6 rather than changing boundary-schema identity.

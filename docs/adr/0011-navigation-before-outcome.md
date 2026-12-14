# ADR 0011 — Read-only navigation before the Outcome engine

## Status

Accepted, 2026-12-14, by the user.

## Context

Planning v0 ([ADR 0010](0010-planning-assistance-before-outcome.md)) produced four sessions on 2026-11-29 and none afterwards. Between 2026-12-05 and 2026-12-14, the fixed-time reminders ([change 0008](../../changes/0008-planning-reminders/SPEC.md)) were dismissed 8 times and opened twice, with no resulting conversation, and 8 reminder runs failed before showing anything ([change 0009](../../changes/0009-pinned-launcher/SPEC.md) fixes that launcher). The user reported organisation and interaction cost as the main problem.

The [12 December design package](../design/2026-12-12/Perseverance-Engineering.md) recommends a summoned, local window that shows what is planned and opens the place to do it, built in small units (§9.1–9.11). Its first unit is navigation, which the foundation roadmap would otherwise defer to Phase 4 (resource preparation) behind Phase 3 (Outcome).

## Decision

- Allow design units **9.1** (local read-only Today view with one user-chosen Obsidian destination) and **9.2** (put that window on the Super+I shortcut) ahead of Phase 3.
- Scope: on demand only. It reads declared intent through the existing resolver, opens the canonical TaskNote or one link the user explicitly remembered, and keeps that link in local private state. No model call, vault write, task-state change, notification, observation-based inference or new service.
- Design units 9.3–9.5 (accepting and editing plans) remain planning work under ADR 0010 and need their own specs.
- Design unit 9.6 is Phase 3 (Outcome). Units 9.7 onward (Stuck, return points, status actions, review, reminder controls) stay behind the Phase 3 gate and the applicable Phase 4 gate, as the foundation requires.
- The design package is a proposal: foundation documents and ADRs win wherever they conflict.

## Consequences

- Phase 3 starts after the navigation units, or sooner if they do not earn use.
- A8 is unchanged: no model-generated interruptions or initiation interventions before the Outcome engine and the deterministic trial.
- An explicit Open is navigation evidence only; it is never evidence of a start or an outcome.

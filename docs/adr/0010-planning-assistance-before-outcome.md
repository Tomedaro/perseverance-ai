# ADR 0010 — Proposal-only planning assistance before the Outcome engine

## Status

Accepted, 2026-11-29, by the user. The terminal conversation it describes was removed on 2026-12-28 at his request; [ADR 0015](0015-keeping-a-day.md) and [ADR 0020](0020-goals-conversation.md) replace it. The sandbox and "nothing is written until he accepts it" still hold.

## Context

The foundation roadmap assumed declared intent already exists in TaskNotes. The user has no plans there: they expect Perseverance to help turn long-term goals into daily plans through conversation. Without that step, the observation and outcome phases have nothing to compare against.

## Decision

Add **Planning v0** ahead of Phase 3:

- A goals note (`Perseverance/Goals.md`) owned by the user, and a conversation (`perseverance-plan`) for goal intake, morning planning, evening check-in and open re-planning.
- A cloud model chosen by the user per conversation: ChatGPT/Codex models through the Codex CLI ChatGPT login, or Claude models through Claude Code with the user's Claude subscription. Called only when the user runs the conversation. It returns a structured proposal (reply, optional goals-note replacement, candidate tasks).
- Deterministic code validates every proposal. Nothing is written until the user accepts it: tasks are created as new TaskNotes files only (never overwritten), and the goals note is replaced only if unchanged since the model read it.
- The model runs in a sandbox that exposes only the Codex home and an empty working directory; it cannot read the vault or home directly. Its context is a bounded packet: goals note, existing task titles/status/dates, a coarse activity state, and the conversation.

This keeps foundation A7 (models propose, code owns state) and P1 (user goals are authoritative). It does not relax A8: no model-generated interruptions or initiation interventions before the Outcome engine and deterministic trial. Proactive triggers (scheduled check-ins, drift prompts) remain later units.

## Consequences

- Planning context (goals, task titles, conversation) is sent to OpenAI or Anthropic, whichever model the user picks, under that subscription's usage limits.
- Model quality is not yet evaluated; Phase 3 outcomes will provide the evidence for whether these plans help.
- Supersedes the "autonomous/AI task selection" exclusion in the inherited roadmap only for user-accepted proposals.

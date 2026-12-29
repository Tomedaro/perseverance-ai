# ADR 0014 — Answers to the user's own thoughts, before outcome tracking

## Status

Accepted, 2026-12-26, by the user, with change 0018.

## Context

The user finds it hard to capture thoughts and questions, and wants to see something useful about them soon after, on the phone and the laptop. Two earlier decisions stood in the way:

- A8 (foundation 09) and ADR 0009 keep model output away from the user until outcomes can be tracked.
- ADR 0013 requires a separate decision before Perseverance writes to the vault.

## Decision

- **A requested answer is not a task-initiation intervention.** The user writes a thought, knowing it will be answered. The answer waits until they look. A8 still applies to everything the system would start by itself: nudges, suggested tasks, coaching and unasked advice.
- **Saving a thought without marking it private is the request.** The user chose automatic answers over pressing a button for each one.
- **A bare link is the exception** (his choice, 2026-12-29): it is kept, and sent only when he presses ASK. No model opens a page here (the laptop reads its title, [ADR 0023](0023-titles-and-the-round.md)), so an answer would be a guess, and an address can hold a key. With words of his beside it, it is a thought like any other.
- **Only the thought's text and fixed instructions are sent,** through the user's ChatGPT subscription, with one pinned model. When that fails, the thought waits. There is no switch to another model, account or paid service.
- **Perseverance may write in `Perseverance/Catch/`,** a folder it owns. Every file there has one writing device. It still may not change the user's notes or tasks; Done, moving a task and milestones need their own decision, as before.

## Consequences

- An answer can be wrong. It is shown as the Council's words, never as a fact about the user, and it changes nothing.
- An opened answer is not evidence of learning or progress, and no goal lights up because of it.
- The text of thoughts leaves the laptop. Private thoughts do not.

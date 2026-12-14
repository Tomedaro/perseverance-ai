# Change 0012 — Planner without the friction

Status: approved by the user 2026-12-14; implemented, live check pending — see [evidence](EVIDENCE.md). Authority: [ADR 0010](../../docs/adr/0010-planning-assistance-before-outcome.md). This is planning work, so it is not gated by ADR 0011. Design: [UX §5 "Change to 30_PLANNER_PROMPT_AND_SCHEMA.md"](../../docs/design/2026-12-12/Perseverance-UX-UI.md) and the parts of [Engineering §9.4](../../docs/design/2026-12-12/Perseverance-Engineering.md) that apply to the existing terminal planner. It is reached through Plan / Ctrl+P in the Today window ([change 0011](../0011-today-shortcut/SPEC.md)) and from reminders.

## Why

From the user's screenshot of an evening start:

| Observed | Cause |
| --- | --- |
| A 12-model list on every launch | `run()` calls `pick_model()` whenever a model list exists, even though a remembered model (`planning/model`) is loaded |
| A model call before the user typed anything, producing "What helped or got in the way of doing what you wanted today?" and a proposal prompt | `run()` starts with `session.turn(None)`; `choose_mode()` turns 19:00 into `evening`, whose guidance asks for a review |
| Goals and task titles sent to the provider without a request | The same automatic first turn |
| Words split across lines | The reply is printed unwrapped in kitty |

The design wants planning to happen only when asked, a visible model only inside Plan, at most one question, a small plan with slack, no review, and an easy exit.

## Behavior

**Start, with no model call.**
- One header line names the model in use, for example `Perseverance planning · Claude Opus · /model changes it · /quit leaves`. The model is the remembered one, `--model`, or the first available.
- The model list appears only after `/model`, or after a usage-limit, not-logged-in or unavailable failure (the existing retry flow).
- `/model` changes the model without sending anything and remembers the choice, as today.

**Local opening line, then wait.** The planner prints a fixed line chosen locally, then waits for input:

| Situation | Opening line |
| --- | --- |
| No goals note | "What would you like to be able to do a few months from now?" |
| Before 12:00 | "What do you want from today? A time budget helps, e.g. "40 minutes around lunch"." |
| Otherwise | "What would you like to plan?" |

- The vault, ActivityWatch and the model are not read before the first non-empty message.
- An empty line does nothing.
- `/quit` (or end of input) before any message exits with no model call, no session log and no vault change.

**Prompt.** `INSTRUCTIONS` keeps Authority, Output fields, the activity-observation note and the language rule ("Reply in the language the user writes in"). It replaces Style, Planning rules and `MODE_GUIDANCE` with the UX §5 text, unchanged:

> Use the user's explicit request as the purpose of this turn. Time of day is a hint. Begin with the useful decision or trade-off. Prefer two short sentences. Ask at most one question, only when its answer changes the plan.
>
> Use only the supplied facts. Treat unobserved work as unknown. Do not infer availability from empty calendar space. Respect a stated time budget, count existing work the user includes in it, allow slack and flag unknown estimates.
>
> For an ordinary day propose one or two genuinely new actions at most unless the user asks for more. Make each title a concrete action. Explain its link to the goal in why. Preserve explicit times. Use a date for a requested day and null for capture. Do not duplicate an existing task or claim to edit it.
>
> If the problem is a dependency, identify what is missing. If the method seems ineffective, distinguish confirmed evidence from your interpretation. Offer one change to the method, scope, timing or goal. It is legitimate to stop.
>
> On refusal, end briefly with goals_note null and tasks empty. If a resource is unknown, say so. Never supply invented locations, launch instructions, hidden commands or claims of completed work. Return only the specified schema.

- **Modes become hints.** `Mode:` lines are replaced by `Time of day: morning|afternoon|evening` plus one intake line when no goals note exists: "No goals note yet: help the user state what matters, one question at a time; propose the goals note as soon as a faithful one is possible."
- **`--mode` stays accepted.** It selects that hint and opening line.
- **Last prompt line.** "Respond to the latest USER message."

**Unchanged:**
- The validator: schema, 12-task cap, 14-day horizon, title and estimate rules, duplicate protection and the goals-note guard.
- Acceptance: "Save this goals note? [y/N]", "Create which? [a]ll, numbers, or Enter for none".
- Sandboxes, providers and context fields.

**Wrapping.** Replies and task lines wrap at word boundaries to the terminal width.

**Deployment.** Re-pin `perseverance-ai` in `~/NixOS` (lock node only) and rebuild.

## Acceptance

Offline, in `tests/planning_smoke.py` plus the isolated gate:

1. Start then `/quit` (and start then end-of-input):
   - zero model calls;
   - no session log;
   - vault digest unchanged;
   - no reader or ActivityWatch call;
   - no model list printed;
   - the header names the remembered model.
2. Opening lines:
   - no goals note gives the intake line;
   - 09:00 gives the morning line;
   - 19:00 gives "What would you like to plan?";
   - no line contains "helped or got in the way".
3. The first model call happens only after a non-empty message, and its prompt:
   - contains that message as the latest USER turn;
   - contains the UX §5 text verbatim;
   - contains a `Time of day:` hint;
   - contains no review instruction.
4. `/model` lists models without sending, switches, and remembers the choice. The usage-limit path still offers another model and resends the same message exactly once.
5. A long reply prints wrapped to a fixed test width, with no line over the width and no word split.
6. Existing intake, decline, no-overwrite, goals-guard, failure, sandbox and login tests pass. `test_model_picked_before_first_message_and_remembered` is replaced by the behaviour in items 1 and 4.
7. The NixOS build succeeds with the new pin.

Live, after `rebuild` (reported by the user; contents not recorded):

8. Plan or Ctrl+P opens the planner. The header and opening line appear without a model list and without waiting for a model.
9. One real request gets a short reply with at most one question. Record the number of proposed tasks and whether anything felt pushy.
10. `/quit` at the opening line leaves no session log.

## Non-goals

No GTK planner, in-window composer or provider shown beside Send (rest of 9.4). No proposal editing or per-item receipts (9.5). No Stuck, return points or review flows. No reminder policy change: reminders still treat a day as planned only after a logged turn. No new context fields, schema changes or provider fallback. Model reply quality is checked live only; offline tests check what is sent, not what the model says.

## Rollback

Revert the repository commit and the `~/NixOS` re-pin, then rebuild. Session logs, the remembered model and the vault are unaffected.

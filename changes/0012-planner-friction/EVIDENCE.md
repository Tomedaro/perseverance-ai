# Change 0012 — evidence

## Implementation

- `perseverance-ai` `29ad137`:
  - **`planning_cli.run()`**
    - Prints one header naming the model (remembered, `--model`, or first available; for example `ChatGPT / Codex (account default)` or `Claude Sonnet`), then a local opening line, then waits.
    - Mode is chosen before the first message from `Goals.md` existence only; the note is read with the first message.
    - The model list appears only on `/model` or the existing failure-retry path.
    - Empty lines are ignored. `/quit` or end of input before a message exits 0.
  - **`PlanningSession.turn()`** now always takes the user's message; there is no automatic opener.
  - **`planning.INSTRUCTIONS`** keeps Authority, Output fields and the activity note, plus "Language: reply in the language the user writes in." It replaces Style and Planning rules with the UX §5 text, verbatim with its original line breaks.
  - **`MODE_GUIDANCE`** is removed. The prompt carries `Time of day: morning|afternoon|evening` (from `--mode` or the clock) and, without a goals note, the intake hint. The last line is "Respond to the latest USER message."
  - **`choose_mode`** takes `has_goals`.
  - **Wrapping:** replies, task lines and accept/decline outcomes are filled to the terminal width at word boundaries, keeping indentation.
- `~/NixOS` `36da668`: `perseverance-ai` re-pinned to `29ad137`; only that lock node changed.

### Spec mismatch

The opening line needs to know whether a goals note exists, so `run()` checks `Perseverance/Goals.md` existence (one `stat`) before the first message. No note content, reader, ActivityWatch or model is touched before the first message.

## Verification, 2026-12-14

`tests/planning_smoke.py`: `ALL PASS (19 tests)`. `reminders_smoke.py`: `ALL PASS (3 tests)`.

Spec acceptance 1–7:

1. `test_start_and_quit_reads_and_sends_nothing`, run twice (explicit `/quit` after an empty line, and immediate end of input). Goals-note, reader and situation functions are replaced by ones that fail, and ActivityWatch is set to an unusable object. Result:
   - exit 0;
   - zero model calls;
   - no session log;
   - vault digest unchanged;
   - the first line is exactly `Perseverance planning · Claude Sonnet · /model changes it · /quit leaves`;
   - no model list.
2. `test_opening_line_is_local_and_never_a_review`: intake (no goals, 19:00), morning (09:00) and evening (19:00) give the three specified lines. None contains "helped or got in the way".
3. `test_first_model_call_carries_the_request_and_the_design_guidance`:
   - an empty line sends nothing;
   - one model call follows the request;
   - the prompt ends with that USER message and "Respond to the latest USER message.";
   - it contains the UX §5 sentences verbatim and `Time of day: evening`;
   - it contains none of "helped or got in the way", "Mode:", "Ask at most two questions" or "open the conversation".
4. `test_model_list_only_on_request_and_the_choice_is_remembered`: `/model` → 3 switches to Claude Sonnet without sending, and the choice is remembered; the next message uses it. `test_usage_limit_offers_another_model_and_resends_the_same_message`: the limit and not-logged-in retries resend the same message exactly once. Declining the retry returns 3.
5. `test_replies_and_tasks_wrap_at_word_boundaries`, at width 40: every printed line is ≤ 40 characters, and the reply, title and why survive word-for-word. The first run caught the unwrapped "declined task" outcome line, which is now wrapped too.
6. Intake, decline, no-overwrite, goals-guard, failure, sandbox and login tests pass, adapted to send a first message. `test_model_picked_before_first_message_and_remembered` is replaced by the tests in items 1 and 4.
7. Isolated gate `nix develop -c bash dev/check.sh`: exit 0, `Standalone offline verification: PASS`, 131 sources compiled. The NixOS system build with the new pin succeeded. Its `perseverance-plan` contains the new instructions, and `printf '/quit\n' | unshare -rn perseverance-plan` printed the header and "What would you like to plan?" with networking unshared, exited 0, and left the planning state directory unchanged.

## Live, 2026-12-14 (user's terminal output; task wording not repeated here)

- **Item 8 — accepted.** The planner showed `Perseverance planning · ChatGPT / Codex (account default) · /model changes it · /quit leaves` and "What would you like to plan?", with no model list and no model call before input.
- **Item 9 — accepted.**
  - The request "What should I do?" got a two-sentence reply, word-wrapped, with no question, one concrete 5-minute date-only French speaking task with a goal-linked why, and no review prompt.
  - The user accepted it (`a`); the planner printed `created task: …`.
  - This is the first planner-created task since Planning v0 went live.
  - Whether anything felt pushy was not reported.
- **Follow-through to 0010/0011.** A read-only `read_today` on the live vault (networking unshared) now returns state `today` with one "Today" row whose target is a `TaskNotes/` note, so Super+I offers the created task directly.
- **Item 10 — not yet observed:** `/quit` at the opening line leaving no session log. A logged session exists for the real request, as expected.

## Rollback

Revert `29ad137` and `~/NixOS` `36da668`, then rebuild.

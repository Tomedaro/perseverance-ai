# Talk about the goals

TALK ABOUT YOUR GOALS in the room GOALS (or `g` twice), or the line under a quiet goal. Decided in [ADR 0020](../adr/0020-goals-conversation.md).

- **The model names changes, `talk.py` decides what each would do.** It tries every change on the present notes before showing it and says how many it left out. A label like `T2` stands for a task, so the model never names a path.
- **ACCEPT writes, NO is remembered** for this conversation, so that it is not proposed again. Notes are read anew for each message.
- **UNDO makes the note again** from what it was, with the other accepted changes. That is why they can be taken back in any order, except when one builds on another.
- What he wants remembered goes under `## To remember`, below the second `#` heading of the goals note.
- **It goes as deep as what he says.** Something small gets one card. For a direction it asks one question at a time, then says back what it understood, and only then proposes whole goals; that is asked of the model in `talk.INSTRUCTIONS`, not enforced. A card that is worked on is replaced where it stands.
- **Tasks under a goal:** "sort my tasks", or a question about what belongs to a goal, brings one card for each goal. Repeating tasks, and notes written in a way the code cannot change safely, are named on the card and stay as they are.
- Only the nearest milestone gets a task. Plans for later ones would be guesses.
- The conversation lives in the panel until START OVER or a restart of the panel. What was not accepted is then gone.
- **The switch** (or `m`) chooses who answers, ChatGPT or Claude; the line beside it says who gets what. The choice is in `~/.local/state/perseverance-ai/home/talk-with.json`. Claude needs one login, `nix run ~/perseverance-ai`, which leaves it in `~/.claude`; the models are in `settings.py`.
- **Sent** with each message, never before the first: see the decision. After a yes in the [lab](lab.md) also his wish to be asked, once before a decision, what would show him that he is wrong. It counts towards the 40 calls a day of [suggestions](tasks.md#suggestions), whoever answers.

## The goals note

A whole goal is written as its `##` heading, why, `There when: …` and `- [ ]` milestones. Below the second `#`: `## Where I am going` (what the Council understood) and `## To remember`.

## The line under a goal

GOALS asks about one goal at a time. A milestone that was marked since he last answered comes first, also when it was marked in Obsidian. Otherwise "Still right?" after three weeks without a finished task, counted from the last one, his last answer, or the day the panel first showed the goal; what he wrote under the goal stands above it. Kept in `~/.local/state/perseverance-ai/home/goal-asked.json`. No model.

Tried on 2026-12-28 with three made-up people and Claude Sonnet, not through this switch but with the same words: the questions grew out of the answers, and a new conversation went on from the note alone. The packaged engine got a fitting answer from Claude the same day. Not seen yet: an answer from ChatGPT.

# Talk about the goals

`g` on home, TALK ABOUT YOUR GOALS, or the line under a quiet goal. Decided in [ADR 0020](../adr/0020-goals-conversation.md).

- **The model names changes, `talk.py` decides what each would do.** It tries every change on the present notes before showing it and says how many it left out. A label like `T2` stands for a task, so the model never names a path.
- **ACCEPT writes, NO is remembered** for this conversation, so that it is not proposed again. Notes are read anew for each message.
- **UNDO makes the note again** from what it was, with the other accepted changes. That is why they can be taken back in any order, except when one builds on another.
- What he wants remembered goes under `## To remember`, below the second `#` heading of the goals note.
- The conversation lives in the panel: it is there again within half an hour, and gone when the panel restarts.
- **Sent to ChatGPT** with each message, never before the first: see the decision. It counts towards the 40 calls a day of [planning](day.md).

## Still right?

Home asks under one goal at a time when nothing was finished for it in three weeks, counted from the last finished task, his last answer, or the day home first showed the goal. The days are in `~/.local/state/perseverance-ai/home/goal-asked.json`. No model.

Not seen live yet: how good ChatGPT's proposals are with his own notes.

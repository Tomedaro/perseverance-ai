# Home

What the panel shows on Super+I. Reading only, except LET GO, which archives a task, and REACHED, which marks a milestone in the goals note and can be undone.

- **Now** holds what is planned with a time around now, else the next thing today. With two tasks at once it asks.
- **Loose ends** are unfinished tasks from earlier days and tasks without a day. LET GO archives one as TaskNotes does, by adding its archive tag: it leaves the lists there too, the note and its day stay, and unarchiving it in Obsidian brings it back. UNDO works for the last one, until its note changes. If TaskNotes is set to move archived notes to a folder, Perseverance does not move them.
- **Skipped in TaskNotes** means gone from today, for one occurrence or the whole task.
- **A calendar entry that makes no sense** (an end before its start, for example) is left out and its note is named; the rest of the day stays. A task note that cannot be read stops the view instead, because it could be the one planned for now; the note is named too.
- Up to 5000 task notes are read, finished ones included. Above that the panel says so instead of showing half a plan.

## Goals

- In `Perseverance/Goals.md`, every `##` heading is a goal until a second `#` heading; what follows is background. `- [ ]` lines under a goal are its milestones. They change in Obsidian, in the [conversation](talk.md) when he accepts it, or by a press on the next one: REACHED.
- A goal's projects are the user's choice; until then, the project with its name. The choice is kept by heading, so a goal renamed in Obsidian is a new one; the conversation takes the choice along.
- **`▸ 11 open tasks`** under a goal lists them, those with a day first, each with START and NOTE.
- A goal glows from completions in TaskNotes: today, yesterday, then fading over about a week. Decided in [ADR 0013](../adr/0013-quickshell-home.md).

## Local state

`~/.local/state/perseverance-ai/home/`: `let-go.json` (the note as it was, for UNDO), `goal-links.json` (heading → projects, `null` = not a goal), `goal-asked.json` ([the line on home](talk.md#the-line-on-home)), `resume.json` ([start](start.md)).

# ADR 0013 — One Quickshell surface in the Amber Cathode style

## Status

Accepted, 2026-12-15, by the user. Implemented in change 0014. The same day the user asked for the desktop bar to move to Amber Cathode too (done in `~/NixOS`).

## Context

On 2026-12-15 the user said they were not eager to use Perseverance. They gave these reasons:
- the Today window is usually empty;
- planning in a terminal with numbered prompts feels like work;
- nothing shows progress;
- it adds little to ChatGPT, LearnHarness and Anki;
- it looks bland and does not match the rest of the desktop.

They asked for "a quickshell beautiful integrated thing, with taste and style". The desktop bar is already Quickshell. Perseverance, though, shows two other looks: a GTK window styled after the 2026-12-12 design package, and a kitty terminal.

A disposable Quickshell prototype with sample data was tried live on the user's desktop. The user compared two palettes:
- **Instrument:** the current desktop theme;
- **Amber Cathode:** the Obsidian theme the vault uses; VT323 pixel type with an amber phosphor glow.

They chose Amber Cathode. They also accepted two ideas from the prototype:
- **Phosphor recency:** a goal's name glows when it was recently worked on, then fades over the days.
- **Milestones:** each goal sits on its own track of user-written milestones.

They found **loose ends** useful: unfinished, unscheduled tasks filtered by the time they have.

## Decision

- Perseverance's interface becomes **one Quickshell panel**, opened with Super+I, in the **Amber Cathode** style. Planning, writes and the bar item join it in later units.
- The panel is a thin QML shell. Python stays the engine:
  - The panel gets one JSON view of home from a command-line entry point.
  - It asks the same entry point to run actions. Selection, kits and validation stay in tested Python.
  - QML never reads the vault and never decides what a task means.
- **Recency comes only from completions recorded in TaskNotes.** That means a task's `completedDate`, or a recurring task's completed instances. Pressing Start, opening something, or ActivityWatch never counts as work (foundation: Start is not evidence of progress). Fading is a hint, never blame: there are no streaks, scores or counts of missed days.
- **Milestones are the user's own,** written as checkbox lines under each goal's heading in `Perseverance/Goals.md`. The panel reads them; it does not invent them. A model may propose them only through the existing goals-note proposal, which needs explicit acceptance.
- **The GTK Today window is removed** once the panel replaces it (clean cutover). The core it rendered stays, and the panel uses it.
- Change 0014 makes **no vault writes**. "Let go" hides a loose end in private local state (since 2026-12-28 it archives the task: [ADR 0016](0016-marking-tasks-done.md)). The following writes need their own ADR, ahead of the Outcome engine:
  - Done;
  - move to today;
  - capture;
  - marking a milestone reached.

## Sequence (each step needs its own spec and approval)

1. **0014: Home panel, read-only.** Now and Today, loose ends, goals with recency and milestones, Start and Open, Let go.
2. **Writes, with their own ADR.** Done, with the question "did that move the goal?"; move to today; capture to Inbox; milestone reached.
3. **Planning inside the panel.** Chat with proposal cards you accept, edit or skip, plus a time budget. The terminal planner is retired.
4. **Bar item.** Next step, Start, a running timer, Done; reminders shown quietly in the bar.

Whether the desktop bar also moves to Amber Cathode is a separate `~/NixOS` decision; this ADR does not decide it.

## Consequences

- One look across Perseverance. The engine stays testable offline, and the QML can be rendered headless.
- A resident Quickshell process costs memory all session. In exchange, Super+I opens instantly.
- Recency depends on the user marking tasks done in TaskNotes. Until writes land (step 2), a finished task only counts once it is marked done in Obsidian.
- Milestones appear only after the user writes them. An empty track shows how to add them.
- The remembered-note picker from change 0010 is dropped with the GTK window. Goals, next steps and loose ends cover its job of never leaving the day empty.

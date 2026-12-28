# ADR 0012 — User-approved Start kits before the Outcome engine

## Status

Accepted, 2026-12-14, by the user, with decision A1 (move already-open kit apps to the task workspace). [ADR 0018](0018-coach-card.md) replaces A1 for applications with several windows, and adds a way to make kits. Implemented in change 0013. Since the terminal planner was removed on 2026-12-28, a step is an application or a page: notes, hints and pages for a named application could only be made there.

## Context

[ADR 0011](0011-navigation-before-outcome.md) allows one navigation destination ahead of Phase 3: the task note, or one remembered Obsidian section. The user has accepted the first planner-created task, a 5-minute French speaking exercise, and asked for one action that opens everything needed to do it.

For French, that is:
- a practice note;
- Anki;
- a ChatGPT "languages" project;
- LearnHarness;
- a reminder to use dictation (Super+C);
- a fresh workspace, so the material is not mixed with other work.

The design package treats opening several resources together as conditional backlog ("Exact pair"), and workspace arrangement as deferred (Direction C). Both wait for evidence of repeated need. That need is now stated by the user directly. The design's two named risks still apply:
- setup can cost more than it saves;
- a fast route to a writing or chat tool can become an efficient way to avoid speaking.

## Decision

- Allow **Start kits** ahead of Phase 3. A kit is a short, user-approved list of steps attached to a project. It is stored locally and runs only when the user presses Start for a task of that project.
- A step is one of:
  - a vault note or heading;
  - an installed application;
  - an https link opened by the default or a named installed application;
  - a fixed local hint.
- No shell commands, arguments, file paths outside the vault, or unknown applications.
- The planner may **propose** a kit. Code accepts a step only when the user typed its name or URL in the same conversation and it resolves locally to exactly one installed application, one vault note or one https URL. The user saves the kit explicitly. Nothing is saved on decline.
- Start may switch to an empty Hyprland workspace and bring the kit's applications there. That happens only on that explicit press, never otherwise.
- Start is navigation. It records no outcome and is never evidence that work happened.
- A8 is unchanged: no model-generated interruptions or initiation interventions. Stuck, return points and intervention stay behind the Outcome gate.

## Consequences

- One kit setup serves every task of its project, including future planner tasks that reuse the project name. Setup and repair time are recorded during real use, against the design's break-even concern.
- The planner context gains the names of projects that have kits, so it can reuse them. No kit contents, URLs or paths are sent.
- Moving windows the user already had open is a real change to their desktop. It is limited to the kit's applications and to the Start press.

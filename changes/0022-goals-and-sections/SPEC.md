# Change 0022 — Goals, and what is not one

Status: approved by the user on 2026-12-27 ("Both"), who asked for the install the same day; see [evidence](EVIDENCE.md).

## Why

Every `##` heading of the goals note counted as a goal. The user's note had three: "Directions", "Constraints" and "Open questions", with the real goals as a list under the first. The Plan view asked which project "Open questions" belongs to, and "Directions" was linked to a project that could not be changed later.

## Behavior

- **The note decides by structure, not by names.** `##` headings are goals until a second `#` heading. Everything below that one is background. This works in any language. The planner is told to write the note this way.
- **A goal's projects are a choice.** Until the user chooses, it is the project with the goal's name. Pressing the project line under a goal on home shows the projects in use; each can be switched on or off, and a goal can have several. A choice replaces the match by name.
- **NOT A GOAL** takes a heading out of the goals: on home, in the Plan view, in drafts and when a day is closed. Home lists such headings below the goals; pressing one brings it back.
- The Plan view still asks once about a goal without a project. The answers are a project, NO PROJECT YET or NOT A GOAL.
- The panel's guess that a note "looks like sections" is removed.

## What is written

Only `goal-links.json` in the private local state: heading → list of projects, or `null` for not a goal. Files with a single project name, written by change 0020, are still read. The goals note is never written by the panel.

## The user's note

A version with one heading per goal was prepared from his own words. It replaces the note only after he has seen and approved it.

## Not included

Editing goals or milestones in the panel, creating projects, and following a renamed heading: a new name is a new goal.

## Acceptance

1. Offline tests: the second `#` heading, code fences, no title; several projects, none, not a goal, old and damaged link files.
2. The panel check switches a project on and off, takes a heading out and brings it back. No note changes.
3. Live: the user's three goals show, and no question is asked about a section.

## Rollback

Revert the commit. The older version ignores the new kind of link and asks again.

# Change 0024 — START opens the right things, and the Coach card

Status: approved by the user on 2026-12-27 ("The screens look great! Both suggestions suit me, build."), from a clickable mock-up. Accepted in the preview the same day ("It works great!"); see [evidence](EVIDENCE.md).

## Why

START led to an empty workspace: the user still had to open Anki, the browser and the right page himself. And once he was working, the only way back to the task was to open home.

## Behavior

- **It learns by itself.** After STOP HERE or FINISHED, when nothing is remembered yet, it asks once: "Open these next time?", with the applications of the task's workspace. The answer holds for every task of the project or only for this one. NOT NOW asks again another time; with nothing ticked, START opens nothing and the question ends.
- **It can be changed on home.** The line under a task says what START opens. Pressing it, or OPENS… on a task in the lists, shows the choice, where any installed application or a page's address can be added. Up to five things. It can be changed at any time and counts from the next START.
- **On which workspace.** A fresh one, or a number from 1 to 10 that the user chooses in the same place, for the project or for one task (asked for by the user on 2026-12-27, after trying the preview). What is open on a chosen workspace stays, and an application that is already there is not opened again.
- **Where things open.** An application with one window is moved to the task. With several, a new window is opened there. If none appears within five seconds, the most recently used one is moved after all. A page opens in the task's own browser window.
- **The card** appears in the corner after START with the task and its line, and after nine seconds shrinks to a small fire with the task's name. A press brings it back. It is shown on the monitor that displays the task's workspace.
- **On the card:** STOP HERE (one line, as on home), FINISHED, and I'M STUCK. The last asks what is in the way and gives one smaller step from ChatGPT, which can be taken, replaced or dropped. "I'm tired" offers to stop, or five more minutes; after those the card comes back once.
- **Its shortcut:** `perseverance-panel-toggle card` shows the card on the present workspace, and pressed again asks where to stop. It fails when no task is started, so that Super+N can show home instead.

[ADR 0018](../../docs/adr/0018-coach-card.md) sets the limits of what is looked at, stored and sent.

## Not included

Preparing material in advance (step 3 of the proposal), positions inside applications, learning pages from the browser, and any judgement of what the user does while a task runs.

## Acceptance

1. Offline tests: one window, several, none, and an application that opens no new one; pages; answers for a project and for one task; refused input; what the prompt holds.
2. The panel check learns two applications, changes them on home, continues, gets stuck and finishes, with the real engine.
3. On real Hyprland: windows end up as described, and what is typed while the card is shown reaches the window below it.
4. Live: the user stops a French task, and the next START opens what he had.

## Trial

It has failed if, after two weeks, the user still opens the same applications by hand after START, or closes the card because it is in the way.

## Rollback

Revert the commit. Older versions ignore answers for one task and for "open nothing", and use the others.

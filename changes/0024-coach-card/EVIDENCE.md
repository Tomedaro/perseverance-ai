# Change 0024 — evidence

## Offline, 2026-12-27

- **Start:** `tests/today_smoke.py` moves an only window and does not start the application again; leaves several where they are and brings the new one; falls back to the latest one when no new one appears; keeps Anki's windows together; opens two pages in one new browser window; and moves a late window once, so the user can move it away.
- **Remembering:** `tests/home_smoke.py` names applications only while a task of this Hyprland session runs, and a failed look does not prevent stopping. Answers for a project and for one task live side by side, "nothing" is kept, and unknown applications, pages without https and a sixth thing are refused. The vault stays unchanged.
- **Stuck:** `tests/day_smoke.py` compares the whole prompt: the task's name, the words and the earlier steps. A private line and application names passed along by mistake do not reach it.
- **Panel:** `dev/panel-check.sh` walks through learning, changing on home, continuing, a smaller step and finishing, with the real engine and a desktop that records its calls. The packaged script shows the card and fails when there is no panel.

## Real Hyprland in a virtual machine, 2026-12-27

The user's Hyprland build ran in a disposable machine with stand-in applications and the real desktop layer.

- Anki, with one window, moved to the new task. The browser had two windows elsewhere: they stayed, and a third opened on the task's workspace.
- Two pages opened after the task's own browser window existed, both when the browser had windows elsewhere and when it was closed.
- Text typed while the card was shown reached the terminal below it. The card took the keyboard for its questions and gave it back.
- With workspace 4 chosen, Anki came there, and a page opened in the browser window on that workspace although another one had been used last.
- With two monitors the small fire was only on the one that showed the task.

## Real answers, 2026-12-27

Five made-up tasks were sent through the user's ChatGPT subscription, in English and Russian. Each answer came in 5 to 7 seconds, in the language of the question, as one small step that left the work to the user.

## Live, 2026-12-27

The user taught it French in the preview (kitty and Anki) and asked for a workspace of his choosing. With that added he tried it again: "It works great!" He asked for the install.

## Not yet observed

- The installed panel, and Super+N opening the card.
- Whether a browser page and ChatGPT open as their stand-ins did.

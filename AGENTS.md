# Perseverance

A home panel on the user's laptop, with a small phone part: catch a thought, start the right things, come back to them, finish them. Python engines print JSON, a Quickshell panel shows it, and TaskNotes in the user's Obsidian vault holds the tasks. `~/NixOS` installs the packages of `flake.nix`.

## Commands

|Purpose|Command|
|---|---|
|Between edits|`bash dev/quick.sh [SECTION…]`: tests that use a changed file, and these sections of the panel check (all, if the panel changed and none is named)|
|Before a commit|`bash dev/quick.sh --all`: every test, the document links, the QML checkers and the whole panel check, in two to three minutes|
|One test file|`nix develop -c python3 dev/run_tests.py tests/day_smoke.py`|
|Try the panel|`bash dev/preview.sh`: beside the installed one, on the user's real plan. Its actions are real|
|Give the phone the present version|`nix develop -c phone-catch/publish.py`: writes to the real vault, so only when he asked to install|
|Ask the user|`python3 dev/board.py FOLDER`|

`NOTHING CHECKS` in the output names a changed file without a test. Pictures and logs of the panel check are in `/tmp/perseverance-panel`; look at them after a visible change.

## Where things are

|Feature|Page|Engine (`python/ai_system/`)|Panel section|
|---|---|---|---|
|The rooms, NOW, goals, rest|[home](docs/features/home.md)|`home.py`, `today.py` (what is planned for now), `goals.py`, `change.py` (one change to one task)|`states walk between tired goals`|
|The list of tasks, suggestions|[tasks](docs/features/tasks.md)|`change.py`, `day.py` (what a model is asked)|`tasks times suggest everywhere`|
|START, what it opens, coming back, the Coach card|[start](docs/features/start.md)|`start.py`, `kits.py` (what it opens), `desktop.py`, `resume.py`, `stuck.py`, `prepare.py`, `aloud.py` (hearing him speak)|`resume coach prepare aloud`|
|Thoughts and answers|[catch](docs/features/catch.md)|`catch.py`, `phone-catch/`|`catch field`|
|The attic: finding again, the evening round, page titles|[attic](docs/features/attic.md)|`attic.py`, `titles.py`|`attic`|
|Recordings|[listen](docs/features/listen.md)|`listen.py`|`listen`|
|Talk about the goals, milestones reached|[talk](docs/features/talk.md)|`talk.py`|`talk direction`|
|The pause before a site, or PipePipe on the phone|[pause](docs/features/pause.md)|`pause.py`, `phone-catch/`|`pause`|
|Today on the phone: one card, moves of the hand|[phone](docs/features/phone.md)|`phone.py`, `phone-catch/today.*`|`phone`|
|Looking back|[past](docs/features/past.md)|`past.py`|`past`|
|Letters: what he expects, sealed until its day; his guess before an answer|[letters](docs/features/letters.md)|`letters.py`, `catch.py`|`letters catch`|
|The lab: questions about himself, answered by trying, and what each changes|[lab](docs/features/lab.md)|`lab.py`, `prepare.py`, `talk.py`|`lab`|
|The house in Obsidian, the signs of the rooms|[house](docs/features/house.md)|`obsidian/`, no Python|`bash dev/house-check.sh /tmp/house`|
|Reminders|[reminders](docs/features/reminders.md)|`reminders.py`|none|

Shared, and the only place for what they do; look here before writing a helper:

|Module|Holds|
|---|---|
|`tasks.py`|What a row shows of a task, and every change to a task note|
|`notes.py`|Allowed paths, headings (`outline`), links to Obsidian|
|`files.py`|Writing files whole, reading JSON, the two refusals: `Told` is shown to the user, `Refused` has a code|
|`daybook.py`|What the questions to a model share: private state, one counted question, rows with a revision, taking labels out of an answer|
|`model.py`|`Question`: one question to ChatGPT, or to Claude where the user chose it, and what he is told without an answer|
|`cli.py`|The command line of every engine: its options and clock, and what he is told when something fails|
|`settings.py`|What belongs to the user: vault, models, the hours of his day (the panel gets them in the home view)|

Tasks are read through `tasknotes_reader.py`, which runs `integrations/tasknotes/read.ts` without network or write access. The panel is `quickshell/home/`.

## Rules

- **The user's notes change only on the press that says so:** ADD TO PLAN, + TASK, TAKE IT, a change to one task (its tick, DONE, LET GO, another day, time or length), REACHED, ACCEPT in the conversation, a paper carried to a shelf in the house, a choice in the attic, or a move of the card on the phone. Only the named fields change, every other byte stays, a note that changed meanwhile is left alone, and it can be undone. Folders of its own in the vault, `Perseverance/Catch` and `Perseverance/Phone`, hold what goes between laptop and phone.
- **A model only proposes.** Code checks what comes back and shows it; nothing is written because a model said so.
- **What goes to a model** is listed on each feature's page. A new kind of data, a new permission or a new moment to call one needs the user's yes and a page in `docs/adr/`.
- **The microphone is on only between SPEAK and THAT'S IT.** What did not end with that press is thrown away.
- **Nothing starts by itself** except the morning reminder, the answers to caught thoughts, up to three exercises for the phone in a language he said yes to, one visit for the title of a caught page, and the pause before a site he named, while something is planned. No other model, account or paid service is used when one fails.
- **A start is a press, not work done.** Goals light up only from tasks marked done. No streaks, scores or blame.
- **Two tasks at the same time stay a question.** Code never picks one.
- **What can be done with a task does not depend on the room.** It is one entry in `change.py` and one key in `TaskMore.qml`, never something a single view can do. What follows a change (`change.follow`) is the same from every place; what is written is not, see the comment there. Which question each room answers: [home](docs/features/home.md#what-each-room-is-for).
- QML decides nothing about tasks. It shows what the engine sent and calls it back.
- The vault, `~/.local/state/perseverance-ai` and the recordings are private: never in a test, a commit or a log. `chatgpt-bundles/` is ignored by Git and may hold them.

## Working here

- **New views and bigger ideas go to the user first,** as three versions on a board that differ in idea, not in shade, and that work rather than show. The shape of `board.json` is at the top of `dev/board.html`. Small changes are just made; he sees them in the preview.
- **In the panel,** each view is a `Room` in its own file, holds its own state and gets `shell.qml` as `panel`: `call`, `refresh`, `say` and what the rooms share. Where it lies is written in the room, never in `shell.qml`, which holds the frame and the Coach's logic. A second thing to do beside a `Key` is a `Quiet`, with its letter. An `id` of another file happens to resolve in QML, so never rely on one. A line of text is `CardField`, a title `Glow` with a `size`, dates and times `Days`, a drawn picture `Pixels`.
- **One page for each feature, always true.** Change it in the same commit. Small fixes need no document.
- In the panel check, never add a fixed pause for something the panel does, nor a pixel position for a button: use `settled`, `keys` and `click LABEL`.
- "Change 0021" in a comment means a record in Git: `git show full-system-2026-12:changes/0021-evening-close/SPEC.md`. That tag also holds the earlier system (session coach, recovery, bridges, task-initiation kernel).

## Ask first

Pushing, anything in `~/NixOS` beyond the pinned version, and any write to the real vault or the phone.

## Read when

|Task|Read|
|---|---|
|What comes next, what is on trial|[roadmap](docs/roadmap.md)|
|Judging whether an idea fits|[charter](docs/charter.md)|
|Asking for a new permission|[decisions](docs/adr)|
|Changing the phone part|[phone-catch](phone-catch/README.md)|

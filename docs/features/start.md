# Start, stop and come back

## START

- Goes to a fresh workspace, or the one chosen for the project or task, and opens what is remembered there: applications and pages, up to five.
- **It learns by asking once,** after a stop, which of the applications open on that workspace to open next time. The line under a task, or OPENS…, changes it. Only the window class, workspace and address are read, never a title. [ADR 0012](../adr/0012-start-kits.md), [ADR 0018](../adr/0018-coach-card.md)
- An application with one window is moved to the task; with several, a new window is opened there. If none appears in about five seconds, the latest one is moved after all. A page goes to the browser's latest window, so the task's own window has to exist first.
- No shell commands and no arguments: only installed applications and https pages.

## Coming back

- STOP HERE keeps one line in the user's words, for each task. A new line replaces the old one. Home shows the last place first, with CONTINUE, unless something is planned for now.
- DONE, on the card or in NOW, marks the task done at once and forgets its place; UNDO brings back both.
- **The lines are private:** not in the vault, not on the phone, in no prompt. [ADR 0017](../adr/0017-return-points.md)

## The Coach card

- In the corner of the task's workspace after START; it shrinks after nine seconds and never takes the keyboard by itself. After five minutes were offered in [NOW](home.md#now), it says when they are over.
- **I'M STUCK sends ChatGPT** the task's name, what the user says is in the way, and steps already offered. Nothing else.

## Something to say

- For tasks of a project whose name begins with a language ("French", "French speaking"), once he said yes: a question to answer aloud, words to guess (five are asked for, three to six are accepted), a way to begin, and an example that appears after he has spoken. [ADR 0019](../adr/0019-preparing-something-to-say.md)
- Prepared when the task is put on today or tomorrow, or at START when nothing is ready; it takes about nine seconds and the card shows it when it arrives. A task that is not done by speaking gets nothing, and is not asked about again.
- **Sent to ChatGPT:** the task's name, the text under the goals of that project in the goals note, words he said he was missing, words that went missing in the [lab](lab.md) if he said yes to that, and the last six questions. The goal is found through its projects, so an unlinked goal is not sent.
- **A set belongs to one task as it was when he asked:** its language, name and creation date. When one of them changes, or the task is over, the set is not shown. Another day or length changes nothing. A new text under the goal does not either: ANOTHER QUESTION uses it.
- **A NO also counts for what is on its way:** each request has a key, and an answer without a wanted key is dropped. The same for a newer request. What was sent cannot be called back.
- A missing word goes along with every request until he used a set that had it. Only the whole word or its whole English hint counts, so a word that came back in other words stays; the oldest of twelve goes first.
- **SPEAK records him,** turns it into text on this computer and, if he agreed to that, asks ChatGPT for one thing to say better. Every press of SPEAK is needed; closing the card throws the recording away. PRACTISE THE BETTER ONE saves it as a missing word. The first recording of a month that is long enough stays, under [looking back](past.md). [ADR 0026](../adr/0026-what-he-says-aloud.md)
- **Sent for the correction:** the language, the question and the text of what he said.
- **He is heard in stretches of at most 28 seconds,** cut at quiet moments. His dictation (Parakeet v3, on this laptop) cannot be told the language; from 30 seconds on it cuts the sound at every pause and guesses anew, and on 31 December half of his first real answer came out as English. A stretch it makes nothing of shows as "…".
- The languages are a list in `prepare.py`; those that can be heard, in `aloud.py`. Switched off or on under `m`, more, on a task.

## On trial until 10 January 2027

It has failed if places are saved but not continued, if he still opens the same applications by hand after START, or if he closes the card because it is in the way. Something to say has failed if he puts it away more often than he uses it, two weeks after its install. Speaking has failed if by 12 January he used SPEAK on fewer than four days, or if the corrections are mostly about what the program misheard.

The panel check uses stand-ins for the microphone and the dictation. The real `pw-record` and his dictation were tried together with synthetic French on 29 December 2026, over a virtual microphone; his own voice followed on 31 December. With the stretches the same recording came out in French, his mistakes included. Whisper large-v3-turbo and Canary 1B v2, told that it is French, were no better: Whisper took ten times as long and could correct him silently.

Hyprland cannot run inside the panel check, so window moves are tested against a stand-in `hyprctl`. After changing them, try the real one: `~/NixOS/modules/desktop/hyprland/tests/centered-layout.nix` shows how to start his version in a virtual machine.

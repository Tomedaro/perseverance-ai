# The attic

Everything that was ever caught, in the room above CAUGHT (`a`). For finding something again, and for ending what lies around.

## The corners

A thought has one corner, by its shape (`kind` in `attic.py`):

|Corner|What lands there|What one can do with it|
|---|---|---|
|Open questions|ends in a question mark|known, plan, keep|
|Unread letters|holds a web address|open the page, keep, let go|
|Loose keys|a word or two|known, keep, let go|
|The trunk|everything else|plan, keep, let go|
|The locked box|marked private|settled, or it stays|

- **He chose the curtain** on 29 December 2026 from four versions: the thing you pick is lit, and the curtain opens on it. Questions had been fireflies that drifted with their text; he found moving text unpleasant. So **no text ever moves by itself**: each firefly sits in its own window pane, and only its light breathes.
- **Settled is not deleted.** Known, let go, kept and planned things leave their corner and the lists in CAUGHT and on the phone. The case still finds them.
- **The box stays shut until he turns the key.** Until then the panel gets no word of what is private, only when it was caught and on which device. Another corner locks it again.
- KEEP AS A NOTE writes a new note on the Desk. PLAN IT makes a task on the day his words named, else a loose end. Both can be undone, like everything here, the last one at a time.

## Finding

- **The detective** asks what one still remembers about a thought when the words are gone: the hour, the device, its shape. Each question is the one that comes closest to halving what is left. They are in `Clues.qml`; a new one is a line.
- **The case** pins up what is left; what an answer or a typed word rules out falls off. Words are found in the thought, its answer and the page's title, without regard to accents.
- **Out of the window** each thought is a star, the oldest on the left. A month can be picked.

All of it happens in the panel, from one read of the files. No model, nothing stored.

## The evening round

- It starts only when he takes the lamp (`r`). In the evening that button is filled, nothing more.
- **One thing from each corner:** first what has an answer waiting, then what has waited longest. What stays is not offered again for a week.
- **Once a week the Desk,** up to five papers, those untouched longest: it stays, goes to a shelf, or into the trash. [ADR 0023](../adr/0023-titles-and-the-round.md) has the limits. Which folders those are is `rooms` in `settings.py`.
- **A paper shows itself:** its first lines without the markup, or its picture, how many words it has and when it was last changed. "FlashCards, untouched for 1757 days" had told him nothing; he had to go and look (31 December 2026). Only on his screen: no model, nothing kept.
- **OPEN IT (`o`) goes to it in Obsidian,** and the lamp waits: a small card in the corner has the same choices, without keys, because the keyboard is his there. A choice there, Super+I or "back to the round" leads back to where it was. What he moved or deleted himself in the meantime is passed over.
- **A paper that was open is moved only after 2.5 seconds.** Obsidian writes what he typed up to two seconds later, and loses it when the note has moved by then (tried with his version).
- At the end the lamp is out and the list says what became of each.

## Titles

The answering service visits each caught address once, only to read the page's title. Never for a private thought, never an address at home. [ADR 0023](../adr/0023-titles-and-the-round.md)

## Local state

`~/.local/state/perseverance-ai/attic.json`: what rests until when, the day of the last Desk, and what UNDO needs, including the text of a note it made.

Tried in the preview and asked for by him on 29 December 2026. On trial until 19 January 2027. It has failed if he finds nothing with it that he was looking for, or takes the lamp fewer than three times.

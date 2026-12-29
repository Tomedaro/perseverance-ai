# ADR 0022 — The house may open by itself and move his notes

## Status

Accepted, 2026-12-29, by the user, from clickable versions: the house at night, among a lighthouse and a floor plan.

## Context

His vault had 97 things at the top and folders that were hard to tell apart. It was sorted into a few rooms the same day. Without an easy way from the Desk to a shelf, the Desk becomes the next heap.

## Decision

- **It opens when Obsidian starts,** beside what was open. He can switch that off.
- **It moves a note on a drag or a press,** through Obsidian, which rewrites the links in other notes. A name that is taken is refused.
- **LET GO uses Obsidian's own trash.** Every change can be undone until the next one.
- **It may bring back an old note,** one a day: the cat. It reads names, dates and sizes, not what is written. No model.
- **It runs on the phone as well.** There it can set where new notes, daily notes, pictures and templates go, on a press, and take a newer version of itself from the synced vault, on a press.

## Consequences

- Code from the synced vault can replace the plugin on the phone. Whoever can write into his vault could already do the same through any plugin on the laptop, but that is why it takes a press.
- It uses parts of Obsidian without a public promise: the options of the daily notes, and what is being dragged. A later Obsidian can break those; `dev/house-check.sh` shows it.

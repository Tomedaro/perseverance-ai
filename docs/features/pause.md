# The pause

A sunset of six seconds over the whole screen when a named site comes to the front of a browser while something is planned for now. Decided in [ADR 0021](../adr/0021-the-pause.md).

- **When:** a planned task or time block with a start and an end is on right now. The panel asks the engine each time; it keeps no plan of its own.
- **Once for each planned thing and visit.** It also comes up when a planned time begins while the site is already in front. Away for less than five minutes is still the same visit.
- **The buttons:** the planned task (START, or back to it), I'M INTENTIONAL (silent until the planned time ends), NOT TODAY ANY MORE. Doing nothing opens the site.
- **The sites** are `pause_sites` in `settings.py`: the name a page title ends with, such as "YouTube".
- **Kept** in `~/.local/state/perseverance-ai/home/pause.json`: counts for each day and site, the answers to "Did it help you?", and a day it is off. Nothing is sent.

## On trial until 18 January 2027

It has failed if he says it did not help, or if it nearly always runs out unanswered. If it came up fewer than five times, the rule "only while something is planned" is too narrow: ask him about another one.

On his Hyprland the panel was seen to recognise YouTube in Zen (2026-12-28); the sunset itself not yet. The panel check uses a stand-in window with a browser's class and title.

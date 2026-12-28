# The pause

A sunset of six seconds over the whole screen when a named site comes to the front of a browser while something is planned for now. Decided in [ADR 0021](../adr/0021-the-pause.md).

- **When:** a planned task or time block with a start and an end is on right now, or a task he pressed START on, for its length. The panel asks the engine each time; it keeps no plan of its own.
- **Once for each planned thing and visit.** It also comes up when a planned time begins while the site is already in front. Away for less than five minutes is still the same visit.
- **The buttons:** the planned task (START, or back to it), I'M INTENTIONAL (silent until the planned time ends), NOT TODAY ANY MORE. Doing nothing opens the site.
- **The sites** are `pause_sites` in `settings.py`: the name a page title ends with, such as "YouTube".
- **Kept** in `~/.local/state/perseverance-ai/home/pause.json`: counts for each day and site, the answers to "Did it help you?", and a day it is off. Nothing is sent.

## On the phone

The same sunset over PipePipe, a [Tasker project](../../phone-catch/README.md) of its own. The rules are those above, with these differences:

- **The app** is `VIDEOS` in `phone-catch/build.py`.
- **It asks only when the app comes to the front,** not when a planned time begins during a video.
- **The first button** opens the task's application (`phone_apps` in `settings.py`): one that START opens, else one the task or its project is named after. Without one it goes to the home screen and locks the phone.
- **The plan** is `Perseverance/Phone/day.json` in the vault, for today and the next day. The panel writes it three seconds after each read and every ten minutes, only when it changed. While the laptop sleeps, the phone goes by the last one.
- **Kept:** counts in `Perseverance/Phone/pause.json`, which the evening question adds to its own; the rest in Tasker's variables.
- NOT TODAY and I'M INTENTIONAL count for the device they are pressed on.

## On trial until 18 January 2027

It has failed if he says it did not help, or if it nearly always runs out unanswered. If it came up fewer than five times, the rule "only while something is planned" is too narrow: ask him about another one.

On his Hyprland the sunset came up over Zen as the planned time began, and its first button started the task (2026-12-28). The panel check uses a stand-in window with a browser's class and title.

On his phone **PAI Pause Try** was seen to work (2026-12-28). Not seen yet: Tasker noticing PipePipe while something is planned, and counts coming back.

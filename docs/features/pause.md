# The pause

A sunset of six seconds over the whole screen when a named site comes to the front of a browser while something is planned for now. Decided in [ADR 0021](../adr/0021-the-pause.md).

- **When:** a planned task or time block with a start and an end is on right now, or a task he pressed START on, for its length. The panel asks the engine each time; it keeps no plan of its own.
- **Once for each planned thing and visit.** It also comes up when a planned time begins while the site is already in front. Away for less than five minutes is still the same visit.
- **The buttons:** the planned task (START, or back to it), I'M INTENTIONAL (silent until the planned time ends), NOT TODAY ANY MORE. Doing nothing opens the site.
- **The sites** are `pause_sites` in `settings.py`: YouTube and AsuraScans, each with a pattern for its page titles.
- **While he [rests](home.md#now)** nothing counts as planned, here and on the phone.
- **Kept** in `~/.local/state/perseverance-ai/home/pause.json`: counts for each day and site, the answers to "Did it help you?", and a day it is off. Nothing is sent.

## On the phone

The same sunset over PipePipe, and over AsuraScans in Fennec, a [Tasker project](../../phone-catch/README.md) of its own. The rules are those above, with these differences:

- **The app** is `VIDEOS` in `phone-catch/build.py`.
- **During a visit:** while PipePipe stays in front, a small task looks every half minute whether a planned time has begun; the add-on's sign of life does the same for AsuraScans each minute. A changed plan is noticed after at most ten minutes.
- **AsuraScans** is told to Tasker by the add-on in `phone-catch/fennec`, which runs on that site only and sends no address.
- **The first button** opens the task's application (`phone_apps` in `settings.py`): one that START opens, else one the task or its project is named after. Without one it goes to the home screen and locks the phone.
- **The plan** is `Perseverance/Phone/day.json` in the vault, for today and the next day. The panel writes it three seconds after each read and every ten minutes, only when it changed. While the laptop sleeps, the phone goes by the last one.
- **Kept:** counts in `Perseverance/Phone/pause.json`, which the question in looking back adds to its own; the rest in Tasker's variables.
- I'M INTENTIONAL counts for the place it is pressed on, NOT TODAY for the whole device.

## On trial until 18 January 2027

It has failed if he says it did not help, or if it nearly always runs out unanswered. If it came up fewer than five times, the rule "only while something is planned" is too narrow: ask him about another one.

On his Hyprland the sunset came up over Zen as the planned time began, and its first button started the task (2026-12-28). The panel check uses a stand-in window with a browser's class and title.

On his phone the sunset came up over PipePipe, its first button was pressed, and the count reached the laptop (2026-12-28). Not seen yet: a planned time that begins during a video there, AsuraScans in Zen. Over AsuraScans in Fennec it came up the same day.

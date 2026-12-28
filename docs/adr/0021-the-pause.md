# ADR 0021 — The panel may stand for six seconds before a site the user named

## Status

Accepted, 2026-12-28, by the user, from three clickable versions: the sunset, with a button for what he meant to do and one that says he is intentional.

## Context

He asked to be stopped from drifting into videos and comics when it neither rests him nor serves a purpose. Everything the panel showed until now was summoned by him, apart from two reminders at fixed times. A study of such a pause ([Grüning and others, 2023](https://doi.org/10.1073/pnas.2213114120)) found that an easy way out had the strongest effect and a short wait some; a message to think about had none.

## Decision

- **Only while something is planned for now,** with a start and an end. No plan, no pause. That was his choice among four rules.
- **START makes a task one for now as well,** for its length, or half an hour without one. Added the same day: he had pressed START two minutes before its time, and the pause stayed away.
- **It comes up when both become true,** also when the planned time begins during a video: that time is his own boundary. The first version waited for the next visit, and so did nothing when he tried it.
- **Six seconds, then the site is there by itself.** He never has to answer. The first button starts the planned task, or goes back to it. "I'm intentional" is silent until the planned time is over, and "Not today any more" until the next day.
- **What is looked at:** the title and class of the window in front, only to see whether it is a browser and the title is that of a site in `pause_sites`. The title is neither stored nor sent. ActivityWatch is not used.
- **No model.** It says what is planned, not what he should think.
- **A task that opens the site itself is not interrupted.**
- **Kept on the laptop:** how often it came up for each site and day, and what he chose. At most once in seven days the evening close asks whether it helped.
- **It never becomes stronger by itself,** whatever he chooses.
- **On the phone the same pause stands before PipePipe,** with which he watches videos there. Tasker notices that this one app comes to the front: its name, nothing else. The first button opens the application the task needs. When the phone has none, it leaves the videos and locks the screen, as he asked.
- **For that the panel writes the times of the plan into the synced vault,** `Perseverance/Phone/day.json`, without a press: titles, times and the application, all of them in his task notes already. The phone writes its counts beside it. Each file has one writing device.
- **AsuraScans,** in Zen like YouTube, and in Fennec on the phone. Tasker cannot see a page without reading the screen, so a small add-on of our own tells it that the site is on the screen, once and then each minute. He chose it over a script in Violentmonkey, which would see every page. It can run on AsuraScans only, reads nothing there, and speaks to this phone only.

## Consequences

- The rule in `AGENTS.md` that nothing starts by itself has a third exception.
- It takes no keyboard: what he types meanwhile still reaches the page behind it.
- A page whose title does not match the pattern of its site is missed; a page of another site with such a title is taken for it.
- For the add-on Tasker listens on port 38417. Another device in the same network could set off the sunset that way while something is planned, and nothing more: the answer is always "ok".
- Fennec accepts signed add-ons only. Mozilla signs it, unlisted, through his own account; a new version needs a new signature.
- Starting the task pauses a playing browser through the desktop's media controls. The video is not closed.
- With few timed tasks it will hardly ever appear.

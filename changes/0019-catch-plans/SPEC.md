# Change 0019 — A caught plan can become a task

Status: approved by the user on 2026-12-26. Built; live acceptance pending, see [evidence](EVIDENCE.md).

## Why

On 2026-12-26 the user caught "Go to the Chinese church tomorrow". It was answered like any other thought. He expected it to be recognised as a plan, offered for the schedule, and followed by a question about what was missing.

## Behavior

- When a thought is something the user intends to do, its answer carries a **plan card** instead of a remark: a short title, the day, the time if one was given, and one question if something needed is missing ("What time?").
- The question is answered with keys, not typing: Morning (09:00), Afternoon (14:00), Evening (19:00), a time, or No time. The day is picked from a week, or left out with No day; a task without a day is a loose end.
- **ADD TO PLAN** creates one TaskNotes task. **JUST A THOUGHT** turns the card into an ordinary read thought. Without a press, nothing is created.
- A plan card whose day has passed says so and asks for a new day. It is never moved by itself.
- After adding, the thought shows the day and time. On the laptop it also opens the task.
- A wish without intent to act now ("maybe one day…") stays a remark. When unsure, it is a remark with an ADD TO PLAN key.

## Dates and privacy

The model still gets no date. It returns the day in relative form ("tomorrow", "next Sunday", "in 3 days", "30 December"), and the laptop works out the date from when the thought was caught. So a thought caught at 23:50 and answered after midnight keeps the right day.

## Writing the task

- The laptop creates the task with the planner's existing create-only routine (ADR 0010). It never overwrites or changes an existing note. A title that already exists is reported, and the user can add the task with its date in the title instead.
- The phone does not write tasks. ADD TO PLAN there writes a request in `Perseverance/Catch/marks/`, and the laptop creates the task when it is on. The phone says "Will be added when your laptop is on" until then.
- One request creates at most one task, also after a crash or a repeated sync.
- A request that reaches the laptop after its day has passed still creates the task on that day, because the user asked for it. It then shows as a loose end.

## Not included

Reminders for the task, repeating tasks, several tasks from one thought, places and calendars, editing existing tasks.

## Acceptance

1. Offline tests: relative days across midnight, month ends and the clock change; passed days; repeated and late requests; an existing title; deletion after adding.
2. A sample of plans, wishes, questions and remarks, in English, French and Russian, is sorted correctly by the real model.
3. Nothing is created without a press.
4. Live, on both devices: "Go to the Chinese church tomorrow" becomes a task on the right day, at the time the user picks.

## Rollback

Revert the commit and import the previous phone project. Tasks already created stay.

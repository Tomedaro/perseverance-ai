# Change 0019 — evidence

## Offline, 2026-12-26

- **Engine:** `tests/catch_smoke.py` covers days counted from the moment of catching (just before midnight, another time zone, a month end, the clock change, 29 February), passed days, late and repeated requests from both devices, a taken title, a crash before and after the task is written, deletion before and after adding, and unusable plans from the model. Without a press there is no task.
- **Phone script:** `tests/phone_catch_smoke.py` checks that the phone and the laptop give each thought the same state, before and after each request.
- **Panel:** `dev/panel-check.sh` opens a plan card by keyboard, moves the day, picks a time, types another one and adds it. The task file has the chosen day and time.
- **Phone page:** driven in Chromium at phone size, with Tasker's functions connected to a real shell and folder: open the card, change the week, No day, another time, Add to plan, then the laptop's result appears by itself.

## Real model, 2026-12-26

Fourteen thoughts in a scratch vault, about 7 seconds each. All were sorted as intended:

- **Plans (7):** "Go to the Chinese church tomorrow", "buy a towel", "J'ai rendez-vous chez le dentiste mardi à 14h30", "Позвонить маме сегодня вечером", "Call the landlord next week about the heating", "30 décembre : rendre les livres à la bibliothèque", "Записаться к врачу через две недели". Days and times were right; "next week" was left open.
- **Unsure (1):** "I could cook something Korean this weekend" stayed a remark with an ADD TO PLAN key.
- **Not plans (6):** a question, two wishes, two observations and someone else's move.

One run of one sample; it shows no error rate.

## Live, 2026-12-26

- The user tried the cards and asked for them to be installed: "The plan cards work great."
- `~/NixOS` takes this version, and the service also watches `Catch/marks`, so a request from the phone does not wait for the timer. The system builds and all its checks pass; the user's rebuild is pending.

## Not yet observed

- A request from the phone answered by the installed service.
- The phone shows the day and time of an added task, but no link to it.

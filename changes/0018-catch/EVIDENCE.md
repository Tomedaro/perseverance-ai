# Change 0018 — evidence

## Phone capture (step 1), 2026-12-26

- **Live:** the user imported the project on the Pixel 8 Pro and reported that the keyboard opens by itself and that it is fast. A thought caught on the phone arrived on the laptop as one complete file with a valid ID.
- **Offline:** `tests/phone_catch_smoke.py` runs the phone's scripts in QuickJS against a real folder.

## Answers and panel (steps 2–4), 2026-12-26

- **Engine:** `tests/catch_smoke.py` covers days offline, partial, duplicate and conflicting files, a crash during a call, deletion during a call, a deleted thought brought back by sync, model failures, the usage limit, the daily limit and two runs at once. Private thoughts never reach the model, and neither do thoughts whose privacy is unclear.
- **What Codex sends:** `codex debug prompt-input` (0.166.0) with the engine's flags shows only the instructions, the thought, and Codex's text about helper agents. By default it also adds the date, time zone, folder and shell.
- **Real answers:** five sample thoughts in a scratch vault, about 7 seconds each. Russian was answered in Russian. A question about a nearby pharmacy was answered with "I can’t tell without your location". No file under `~/.codex` contained the text.
- **Panel:** `dev/panel-check.sh` drives the CAUGHT section by keyboard, with the real engine on a scratch vault.
- **Phone page:** driven in Chromium at phone size, with Tasker's functions connected to a real shell and folder: list, open, back, read and delete.

## Live, 2026-12-26

- The user tried the panel in the preview and the page in Tasker: "It works great, the back gesture too."
- In a transient systemd unit, two files moved into a scratch folder were both answered, about 14 seconds after the last one arrived.
- The user noted that "Go to the Chinese church tomorrow" was answered as a thought, not offered as a plan: [change 0019](../0019-catch-plans/SPEC.md).

## Not yet observed

- The installed service on the running system: built and checked in `~/NixOS`, awaiting the user's rebuild.
- Airplane mode, and the one-week trial.

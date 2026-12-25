# Change 0015 — Listen row: play an approved recording on request

Status: approved by the user 2026-12-25; deployed, on trial until 2027-01-08 — see [evidence](EVIDENCE.md). Builds on the home panel from [change 0014](../0014-home-panel/SPEC.md).

## Why

The user has local voice recordings they like hearing at particular moments, and approved 16 of them after listening. This unit puts them one press away in the home panel. It is a trial: keep it only if it gets used.

## Behavior

A row under the Now card: `LISTEN  STARTING · COMING BACK · TOO MUCH · STUCK · DONE`.

- **The user picks the moment.** Nothing infers it, and nothing plays without a press.
- **One press plays one clip.** Each moment rotates through its own clips. The position is kept in the panel's memory only.
- **Stopping:**
  - pressing the playing key stops it;
  - pressing another key stops it, then plays the new one;
  - Start, Retry and anything that hides the panel stop it.
- **Limits:** a clip is cut at 20 seconds. There is no repeat.
- **Failure:** the panel says "Couldn't play that clip." Everything else keeps working.
- **Hidden when unavailable:** a moment with no playable clip has no key. With no keys, or no listen command, the row is absent and the panel is laid out as before.

Hearing a clip is never evidence of starting, progress or completion, and nothing about it is recorded.

## Clips

- The catalogue is `$XDG_DATA_HOME/brown-player/catalog.sqlite3` (default `~/.local/share/…`). It is made by a separate local tool and opened read-only here.
- Only approved clips count. The first comma-separated part of a clip's note names its moment: `starting`, `coming back`, `too much`, `stuck` or `done`.
- A clip whose source file is missing or has changed size or modification time is skipped.
- The catalogue is read each time the panel opens and at each press, so approvals and removals need no rebuild.
- Recordings, transcripts and the catalogue never enter this repository or the Nix store.

## Implementation scope

- `python/ai_system/listen.py`, packaged as `perseverance-listen` with FFmpeg and `pw-play`:
  - `moments` prints the moments that have a playable clip;
  - `play MOMENT [--after ID]` prints the chosen clip's ID, then decodes and plays it. SIGTERM stops the player and deletes the decoded audio.
- `quickshell/home/shell.qml`: the row. The command comes from `PERSEVERANCE_LISTEN_CMD`, which the panel package sets.
- `flake.nix`: the `listen` package, and FFmpeg in the development shell for the test.

## Acceptance

Offline gate (`dev/check.sh`) with new `tests/listen_smoke.py`, using synthetic audio and a fake player:
1. `moments` lists only moments with an approved, playable clip, in the fixed order; a missing or unreadable catalogue gives none.
2. `play` rotates and wraps, plays exactly the catalogued time range, and leaves no decoded audio behind.
3. Revoked, unknown, missing-source and changed-source clips never reach the player.
4. A failing player gives a non-zero exit. SIGTERM ends the player.
5. The catalogue is unchanged after every command.

Headless panel check (`dev/panel-check.sh`) with a fake listen command:
6. Without the command, the existing checks pass unchanged.
7. With it, the row renders, opening the panel plays nothing, and presses produce the exact play, rotate, stop and switch sequence. Hiding the panel stops playback.

Live, after `rebuild`, observed by the user:
8. Each key plays through the current output. Pressing again and Esc cut the sound.
9. After two weeks: keep or remove.

## Non-goals

- Automatic or reminder-triggered speech, model selection, synthetic voices, and use of tasks or activity to choose a clip.
- Choosing an output device. If headphones disconnect, a pressed clip uses whatever output is current.
- Stopping on screen lock: a clip already playing finishes, within the 20-second limit.
- A keyboard shortcut for the row.

## Rollback

Revert this change's commit and update the pin in `~/NixOS`, then rebuild. To hide the row without a rebuild, move the catalogue away. No other state is created.

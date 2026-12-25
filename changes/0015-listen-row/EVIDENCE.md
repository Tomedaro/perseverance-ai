# Change 0015 — evidence

Approved by the user on 2026-12-25 from a description of the row, its moments and its limits. Deployed the same day.

## Offline, 2026-12-25

- **Gate:** `nix develop -c bash dev/check.sh` passed, including the new `tests/listen_smoke.py` (synthetic audio, real FFmpeg, fake player), which covers acceptance items 1–5.
- **Panel:** `dev/panel-check.sh` passed with the final code.
  - The existing states, keyboard walk and hover check run without a listen command, so without the row.
  - The new section clicks the row and compares the exact calls: play, stop, rotate, switch, stop on hide, and a failing clip with its message. Opening the panel only asked for the moments.
- **Package:** `perseverance-listen` and the panel package build.
- **Real catalogue, silent:**
  - all five moments are offered;
  - all 16 approved clips decode and rotate in order, with a fake player;
  - the packaged command with no reachable audio server exits 1 and leaves no decoded audio.

## Findings

- `wlrctl` removes its virtual pointer after each command, before Qt has bound it, so its clicks never reach the panel. The new section uses `tests/panel/pointer.py`, which stays connected.
- The existing hover check, which still uses `wlrctl`, failed once in eight runs with this change and passed in the others. It passed in the one run of the previous commit. Rendering without the row differs from that commit only by sub-pixel glow noise.

## Live, 2026-12-25

- The running `perseverance-panel.service` is the build with the row (started 14:47).
- The user reported that it works and sounds great. Stopping mid-clip and Esc were not reported individually.

## Not yet observed

- The two-week keep-or-remove decision (item 9, due 2027-01-08).
- A clip during an output change or a screen lock. A playing clip is not stopped by the lock (see the spec's non-goals).

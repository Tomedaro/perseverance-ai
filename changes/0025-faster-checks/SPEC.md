# Change 0025 — Faster checks

Status: asked for by the user on 2026-12-27 ("if there is anything to improve, make smarter, then sure let's do it like that"). Development tools only; the installed panel behaves as before.

## Why

Small changes took as long as large ones. Choosing the workspace for START was a few lines, and took 25 minutes, 22 of them spent waiting for tools. Over the project's 32 requests about four fifths of all tool time went to the panel check, the gate, system builds and virtual machines.

The checks were slow because they waited, not because they worked: the panel check held 182 seconds of fixed pauses, the gate ran 46 test files one after another, and two of them read the same scratch notes again and again. The panel check also clicked at pixel positions, so moving one line of the panel broke steps that had nothing to do with it.

## What changes

- **The panel check waits for the panel, not for the clock.** A channel that exists only with `PERSEVERANCE_CHECK=1` tells whether anything is still under way and where a button with a given label is. Clicks and keys remain real ones.
- **Its nine sections run side by side,** each on its own display, and can be run alone.
- **The gate runs its tests side by side.** Answers of the pinned reader are reused within a test file while the scratch vault is byte for byte the same; the reader's own tests never do this.
- **`dev/quick.sh`** is the check between edits: tests that use a changed file, and the named sections. `dev/quick.sh --all` is everything, before a commit.

No test or assertion is removed. Every step of the old panel check is still made.

## Acceptance

1. The same test files, suites and panel steps run as before.
2. Breakage put in on purpose, in the panel and in the engine, is found and named.
3. The panel check passes several times in a row.

## Rollback

Revert the commit. Nothing installed depends on it.

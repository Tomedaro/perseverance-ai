# Change 0007 — Planning v0

Approved by the user (option A, cloud model through their Codex/ChatGPT login). Decision record: [ADR 0010](../../docs/adr/0010-planning-assistance-before-outcome.md).

## Behavior

- `perseverance-plan` (flake package `plan`, default package) opens a terminal conversation. Mode is chosen automatically: no goals note → intake; before 12:00 → morning; from 18:00 → evening; otherwise open chat. `--mode` overrides.
- Each turn reads the goals note, the TaskNotes snapshot (pinned reader) and a coarse Current Situation, and sends a bounded prompt to `codex exec` with a JSON output schema.
- Proposals are validated: task titles safe as filenames, no `#`, ≤120 chars, not duplicating existing tasks; schedule null / date / local datetime within 14 days; estimate 5–480 min; ≤12 tasks; goals note ≤32 KiB without `#task`.
- The user accepts the goals note (diff shown) and chooses which tasks to create. Accepted tasks become new files in the vault's configured TaskNotes folder with `tags: [task]`, `status: open`, and `createdBy: perseverance-planning`. Existing files are never overwritten.
- Decisions are fed back into the conversation. Full conversation logs are kept locally (`~/.local/state/perseverance-ai/planning/`, mode 0600), not in the vault.
- Model unavailable (usage limit, not logged in, network, invalid output): a clear message and no changes.
- Model choice (user request): before the first message the user picks from the models the Codex CLI lists for the account (its local model cache) or the account default; Enter keeps the last choice, remembered in local state. `/model` switches during the conversation. On a usage limit or unavailable model, the model is marked "limit reached" and the user may pick another; the same message is resent. `--model` skips the picker.
- Claude (user request, in addition to Codex): Claude Opus/Sonnet/Haiku aliases through the pinned Claude Code CLI with the user's Claude subscription. Runs `claude -p` with no tools, no MCP or user settings, no session persistence and a JSON schema, in the same sandbox shape (only `~/.claude` and an empty work dir visible). Sign-in: `--login-claude` (`CLAUDE_CONFIG_DIR=~/.claude`). Not signed in is switchable like a usage limit. The planner package allows exactly the unfree `claude-code` package.
- Hotkey (user request): **Super+I** in `~/NixOS` opens kitty with class `perseverance-plan`, floating and centered at 1100×750, running `nix run ~/perseverance-ai`; the window stays open if the program fails.

## Acceptance

Offline: validation, accept-only writes with real reader round-trip, decline-all no-op, no overwrite, goals-note conflict refusal, history unchanged on failure, Codex sandbox view and failure classification; full isolated gate. Live: one real conversation with the user.

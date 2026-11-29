# Change 0007 — evidence

## Implementation

- `python/ai_system/planning.py`: proposal schema and instructions, `CodexModel` (sandboxed `codex exec --ephemeral --ignore-user-config -s read-only --output-schema`), validation gate, context packet, create-only task writer, hash-guarded goals note, local session log.
- `python/ai_system/planning_cli.py`: `PlanningSession` and the `perseverance-plan` conversation loop.
- `declared_intent_cli.build_tasknotes_situation` accepts a pre-read snapshot so a turn reads the vault once.
- `flake.nix`: package `plan` (default) bundling Python, the pinned TaskNotes reader, nixpkgs `codex` 0.166.0 and bubblewrap.
- `tests/planning_smoke.py` (14 tests) in the broad smoke list.
- Model choice: `list_models` reads the Codex model cache (listed models only, safe slugs), `CodexModel.with_model`, picker and `/model` in the CLI, last choice remembered in `~/.local/state/perseverance-ai/planning/model`; `model_unavailable` classified alongside usage limits.

## Codex connection

Pinned `codex` 0.166.0 in the sandbox authenticated with the existing ChatGPT login (`auth_mode: chatgpt`) and reached the account default model (`gpt-6.2-sol`). The request was refused with the plan usage limit ("try again at Nov 29th, 2026 2:15 AM"). Codex writes token refreshes into `~/.codex`, which is the only home path the sandbox binds read-write.

## Offline verification

`nix develop path:/home/daniil/perseverance-ai -c bash dev/check.sh` — exit 0, `Standalone offline verification: PASS`; 126 Python sources compiled; all broad smoke scripts including `planning_smoke.py`; full task-initiation/public/generated gates. `nix build path:/home/daniil/perseverance-ai#plan` succeeded.

Tests cover: invalid/unsafe/duplicate/out-of-horizon tasks and `#task` goals notes rejected, 12-task cap; intake conversation writing only the accepted goals note and the selected task, with the pinned reader discovering that task with its schedule and estimate, and decisions fed back into the next prompt; declining everything leaves the vault byte-identical; existing notes never overwritten; goals note edited mid-conversation is not replaced; model failure leaves vault and history unchanged; the sandbox shows only `/home/user/.codex` and `/work/schema.json` and hides other paths; usage-limit, login and invalid-output failures are classified without raw logs.

Model-choice tests: the picker runs before the first model call and `/model` switches without sending; the choice is remembered; a usage limit marks the model, offers another, and resends the same user message exactly once with the new model, without vault changes; declining the switch exits with code 3; the model list keeps only listed models, in priority order. The full gate was re-run after this change: exit 0, `Standalone offline verification: PASS`.

Claude provider: `ClaudeModel` with a shared `_sandbox`; flags checked against the pinned Claude Code 2.1.318 (`-p --output-format json --json-schema --tools "" --no-session-persistence --setting-sources "" --strict-mcp-config`), which accepted them and returned `{"is_error":true,"result":"Not logged in · Please run /login","structured_output":null}` from a temporary config dir. Tests: Claude runs with tools empty and a schema, sees only `/home/user/.claude`, hides other paths, returns `structured_output`; missing credentials never call Claude; usage limit (`resets …`), not-logged-in and missing structured output are classified; the picker groups both providers, switching between them resends the same message once. Live: the packaged picker listed 11 Codex entries and 3 Claude entries; choosing Claude without sign-in showed the login hint and offered another model. The full gate passed again. Claude is not signed in yet, so no live Claude response has been observed.

## Live acceptance

2026-11-29, reported by the user: Super+I opened the floating planner, Claude answered, and the user accepted the proposed goals note. Observed metadata only (contents not read): `Perseverance/Goals.md` exists (779 bytes); two local session logs; three recorded decision turns; remembered model `claude:opus`; no planner-created tasks yet. The task-creation path has offline coverage only (real-reader round trip) until the first accepted daily plan.

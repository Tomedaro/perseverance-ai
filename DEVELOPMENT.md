# Development guide

## First rule

Before changing behavior, read:

1. `CURRENT_STATE.md`
2. `SAFETY_MODEL.md`
3. `PROTOCOLS.md`
4. `MODULES.md`
5. `docs/ARCHITECTURE_FINDINGS.md`
6. `docs/REFACTOR_BACKLOG.md`

Do not use deleted or historical TODO material as authority.

## Change classes

### Documentation-only changes

Allowed when they clarify current behavior, roadmap, protocols, safety boundaries, operations, or audit findings. Documentation may be rewritten aggressively if it improves truth and reduces stale ambiguity.

### Protocol changes

Require updates to:

- `PROTOCOLS.md`;
- tests or smoke checks;
- module docs for every writer/reader;
- safety notes if side effects are involved.

### Behavior changes

Require a small patch, explicit verification, and no hidden expansion of authority. Behavior changes that affect TaskNotes, live actions, or question/session lifecycle require tests.

### Dangerous changes

Treat these as high-risk:

- adding direct TaskNotes writes;
- broadening action authority;
- allowing LLM/planner code to write live action queue entries;
- executing shell commands from Obsidian/Templater surfaces;
- replaying stale action files automatically;
- making adaptive learning automatic without controls and evidence.

## Boundary rules

### LLM/planner paths

LLM-facing code may read, classify, summarize, propose, and draft. It must not silently create, edit, archive, delete, launch, execute, or mutate durable commitments.

### Obsidian paths

Obsidian surfaces are review clients. They may write bounded message/action decisions to the Obsidian protocol paths. They must not call shell commands, approval bridges, live action bridges, or TaskNotes apply/promote code directly.

### Action bridge

Live actions belong in `AI/inbox/actions/*.json`. The action bridge owns validation, idempotency, journaling, and side effects.

### TaskNotes

TaskNotes is the durable human commitment surface. New code should produce reviewable drafts unless the real deterministic reviewed apply writer, journal, conflict handling, and tests are complete. Dry-run apply validation alone is not mutation authority. Historical direct writers have been removed or disabled and should not be reintroduced.

## Required verification before behavior patches

Run from the repository root on the target machine:

```bash
cd /home/daniil/NixOS
git diff --check
modules/programs/ai/dev/run-smoke.sh
modules/programs/ai/dev/check-ai-live.sh
modules/programs/ai/dev/audit-ai-project.sh --verbose
git status --short --branch
stale_typo='They''do'
stale_repo='$''REPO/'
stale_obsidian='AI/inbox/from-'"obsidian"
grep -RIn --color=never "$stale_typo\|$stale_repo\|$stale_obsidian" modules/programs/ai || true
```

For docs-only patches, at minimum run `git diff --check` and the grep consistency check. The grep check may report explicitly marked legacy/diagnostic references; unmarked dependencies are the concern. Run smoke tests when docs change protocol names, commands, paths, or safety claims.

## Verification tiers

Use the smallest tier that matches the change, and escalate when a patch touches commands, paths, safety claims, schemas, live state, or side-effect boundaries.

| Tier | Applies to | Verification |
| --- | --- | --- |
| Docs-only | Documentation truth cleanup that does not change behavior, commands, paths, schemas, or safety claims. | `git diff --check`; `modules/programs/ai/dev/llm/check-ai-docs.sh`; `modules/programs/ai/dev/llm/check-llm-patch.sh`; stale-pattern grep when relevant. |
| Behavior | Source, script, test, protocol, bridge, or documentation changes that affect commands, paths, schemas, safety claims, or side-effect boundaries. | Docs-only checks plus `modules/programs/ai/dev/run-smoke.sh`; add targeted checks for the touched module when needed. Task-initiation changes must also run `modules/programs/ai/dev/run-task-initiation-tests.sh --full` in a Python environment containing both `pytest` and `hypothesis`. |
| Staged | Any AI project patch that is ready to commit. | Stage the intended AI files, then run `modules/programs/ai/dev/llm/verify-staged-ai.sh`. This command intentionally fails with `[error] no staged AI project changes` when no AI patch is staged. |
| Live diagnostic | Inspection of live AI project state. | Prefer safe-by-default diagnostics: `modules/programs/ai/dev/check-ai-live.sh` and `modules/programs/ai/dev/audit-ai-project.sh --verbose`. Do not mutate live queues unless explicitly testing a mutating flow. |


For a temporary Nix environment with the task-initiation full-gate dependencies:

```bash
nix-shell \
  -p 'python3.withPackages (ps: with ps; [ pytest hypothesis ])' \
  --run 'bash modules/programs/ai/dev/run-task-initiation-tests.sh --full'
```

`task_initiation_state_machine_smoke.py` runs bounded generated Hypothesis command sequences against the real kernel and SQLite store. It is a targeted lifecycle safety net, not exhaustive proof or a substitute for deterministic corruption and concurrency suites.

## Documentation rules

- `CURRENT_STATE.md` contains implementation truth.
- `ROADMAP.md` contains planned work.
- `docs/REFACTOR_BACKLOG.md` contains actionable refactors and risks.
- `PROTOCOLS.md` contains path and ownership orientation.
- `docs/SCHEMA_REGISTRY.md` inventories versioned schema identifiers.
- `SAFETY_MODEL.md` contains authority and side-effect boundaries.
- ADRs record decisions that should survive future refactors.
- `workflow/OPEN_QUESTIONS.md` contains unresolved architecture decisions.

Do not duplicate stale claims across many files. Link to the canonical source instead.

## Product intelligence rules

Adaptive behavior must be introduced slowly:

1. document the learning loop;
2. add explicit feedback controls;
3. add scenario evals;
4. add optional planner metadata;
5. only then make policy adaptation automatic.

Silence, deferral, and smaller steps are valid successful outputs.

## Commit style

Prefer small commits:

1. docs truth surfaces;
2. tests for current dangerous paths;
3. behavior hardening;
4. new capability model;
5. product evals;
6. adaptive features.

Each commit should be reviewable without requiring the reviewer to infer hidden authority changes.

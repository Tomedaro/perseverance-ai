# Perseverance AI

A local-first assistive execution system that helps turn self-chosen intentions into real action with minimum intervention burden.

## Status

Product development now lives in this standalone repository, `~/perseverance-ai`.
Its history was extracted from the AI-refactor checkpoint without changing the source subtree.
The repository now owns a pinned development environment and standalone offline verification entry points.
This is not a newly deployed application or a second task database; live integration gaps remain in the current-state inventory.

Start with [current state](CURRENT_STATE.md) for evidence and limitations.

## Reading map

- [Product charter](docs/foundation/00_PRODUCT_CHARTER.md): purpose, autonomy, and non-goals.
- [Target architecture](docs/foundation/02_TARGET_ARCHITECTURE.md): ownership and boundaries.
- [Foundation executive memo](docs/foundation/EXECUTIVE_MEMO.md): strategic correction.
- [Roadmap](ROADMAP.md): active sequence and gates.
- [Development](DEVELOPMENT.md) and [AGENTS.md](AGENTS.md): scoped work and verification.
- [ADR 0009](docs/adr/0009-standalone-foundation.md): foundation precedence over inherited plans.
- [Operations](OPERATIONS.md): current operational limits.

The numbered documents in [docs/foundation](docs/foundation) are the accepted design baseline, not claims that every capability is implemented.

## Product loop

User-owned intent and bounded factual observations feed a deterministic, uncertainty-aware Current Situation projection. A separate receptivity/burden gate chooses silence or minimum useful help. Outcome evidence records what happened, not just which button was clicked.

Canonical ownership:

- TaskNotes/mdbase owns planning state.
- ActivityWatch is the target ambient observation source.
- Tasker remains the explicit phone interaction edge; Syncthing transports files.
- Perseverance owns session lifecycle, reconciliation, policy, and outcome evaluation.
- Models are proposal-only and enter after the deterministic baseline trial.

## Development and deployment

Do not develop the embedded NixOS copies in parallel.
The existing `python/ai_system`, bridge, test, and Nix module directories retain their layout.

From this checkout on Linux:

```bash
nix develop -c bash dev/check.sh
```

The lockfile pins Python, pytest, Hypothesis, and verification tools. The aggregate gate runs the existing broad smoke and full task-initiation tiers with source read-only, the personal home hidden, and external networking/runtime sockets unavailable. Temporary fixtures remain writable. Nix may fetch the pinned environment before entering the offline sandbox.

Use `nix develop` for an interactive shell; see [development](DEVELOPMENT.md) for narrower checks and limitations.
NixOS remains a separate deployment consumer. No host rebuild helper or product-service activation is part of this developer workflow.

## Read-only declared intent

Phase 1 adds a pinned TaskNotes/mdbase planning reader into the existing Current Situation projection. See [usage and safety boundaries](docs/tasknotes-intent.md) and [acceptance evidence](changes/0003-declared-intent/EVIDENCE.md).
Unscheduled/due-only/date-only records do not become current-now intent; overlapping commitments remain ambiguous. The interface reads an explicit vault under an enforced read-only/no-network boundary and never starts a service or changes tasks.

## Planning conversation

```bash
nix run ~/perseverance-ai
```

To plan a day, press **Super+I**, then `p`; see [Change 0020](changes/0020-plan-view/SPEC.md). The conversation remains for the goals note: run `perseverance-open`. You pick a model first — ChatGPT/Codex models (your ChatGPT login) or Claude Opus/Sonnet/Haiku (your Claude subscription through Claude Code; sign in once with `nix run ~/perseverance-ai -- --login-claude`). Enter keeps the last one; `/model` switches at any time. If a model is out of usage or not signed in, you are offered another one and your message is resent; nothing is changed meanwhile. The model only proposes; you accept the goals note and choose which tasks to create in TaskNotes. Options: `--mode intake|morning|evening|chat`, `--model codex:<slug>|claude:<opus|sonnet|haiku>` (skips the picker), `--no-activitywatch`. See [ADR 0010](docs/adr/0010-planning-assistance-before-outcome.md) and [Change 0007](changes/0007-planning-v0/SPEC.md).

To close a day, press **Super+I**, then `e`: mark each unfinished task done, tomorrow or let go, add anything else you finished, and press CLOSE THE DAY. Only that writes to your tasks, and it can be undone; see [Change 0021](changes/0021-evening-close/SPEC.md).

START goes to a fresh workspace and opens what you use for that project. It learns this when you stop: it names the applications you had open and asks once. Press the line under a task, or OPENS… in the lists, to change them, add a page or choose the workspace. While you work, a small card stays in the corner: STOP HERE, FINISHED, or I'M STUCK for one smaller step from ChatGPT; see [Change 0024](changes/0024-coach-card/SPEC.md).

When you stop, on the card or on home (`s`), write what comes first next time. Home then shows that task first, with CONTINUE (`n`). These lines stay on this computer; see [Change 0023](changes/0023-resume/SPEC.md).

In the goals note (`Perseverance/Goals.md`), every `##` heading is a goal, until a second `#` heading: what is below that one is background. Finished tasks light a goal through its projects. Until you choose, that is the project with the goal's name; press the project line under a goal to change it. See [Change 0022](changes/0022-goals-and-sections/SPEC.md).

Reminders: at 09:00 a notification offers "Plan now", which opens the Plan view, and at 19:00 "Close the day". The morning one is skipped when you already planned that morning or kept the day; the evening one when you closed the day, kept tomorrow or had a planning conversation that evening. Configured in `~/NixOS` (`modules/services/perseverance`); see [Change 0008](changes/0008-planning-reminders/SPEC.md).

## Implementation references

[PROTOCOLS.md](PROTOCOLS.md), [SAFETY_MODEL.md](SAFETY_MODEL.md), [MODULES.md](MODULES.md), and [docs/SCHEMA_REGISTRY.md](docs/SCHEMA_REGISTRY.md) describe inherited contracts and implementation boundaries. Code and tests establish behavior; historical verification does not certify the current installation.

[ARCHITECTURE.md](ARCHITECTURE.md), [PHILOSOPHY.md](PHILOSOPHY.md), [EXTENSION_MODEL.md](EXTENSION_MODEL.md), and `workflow/` preserve earlier design context. They do not override the foundation or authorize new scope.

## Next work

The [read-only inventory](changes/0001-rebaseline/EVIDENCE.md) records TaskNotes/mdbase, ActivityWatch, phone, and deployment prerequisites.
[Standalone portability](changes/0002-standalone-portability/SPEC.md) provides the development baseline; [Phase 1](changes/0003-declared-intent/SPEC.md) covers the read-only intent adapter. ActivityWatch observation, Outcome, phone/UI acceptance, and deployment remain separately scoped phases.

The upstream MIT notice is retained in [LICENSE](LICENSE).

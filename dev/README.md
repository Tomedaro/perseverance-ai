# AI dev workflow


Development posture: this is a local-first adaptive AI companion. Make the system more agentic by improving context, proposals, review artifacts, gates, outcomes, diagnostics, and adaptation. Do not make it more agentic by silently expanding mutation authority.

Repo-owned commands for local development, controlled live checks, and before-push validation.

## Before pushing AI changes

Run the isolated offline gate before `git push` (from the repository root):

```bash
nix develop -c bash dev/check.sh

git status --short
git diff --check
git diff --stat
```

Expected result:

* offline gate exits `0`
* `git diff --check` is empty
* `git status --short` only shows files you intend to commit, or nothing after commit

Live checks and the audit are explicit operator diagnostics, not prerequisites for offline verification. They access local services and data; the phone checks run the installed bridge once.

## Commands

### Smoke tests

```bash
dev/run-smoke.sh
```

Runs Python syntax checks and the AI smoke suite.

### Task-initiation baseline

```bash
AI_DIR=/path/to/vault/AI \
dev/run-task-initiation-baseline.sh --pretty
```

Reads the existing task-initiation kernel database and optional immutable Card
Receipt evidence to derive pre-Outcome mechanical latency/action/revision
metrics. It is read-only and omits task labels unless
`--include-task-labels` is explicitly supplied.

### Live AI check

```bash
dev/check-ai-live.sh
```

Inspects the live AI services and queues. Default mode is compact and mostly inspect-only. It runs the safe passive phone bridge once check:

```bash
phone-bridge --once
```

It does **not** process live action, recovery, trigger, or outcome queues unless explicitly requested:

```bash
dev/check-ai-live.sh --process-actions
dev/check-ai-live.sh --run-recovery
dev/check-ai-live.sh --run-trigger
dev/check-ai-live.sh --run-outcomes
```

Use mutating flags one at a time when debugging live state.

Use verbose mode when the compact output is not enough:

```bash
dev/check-ai-live.sh --verbose
```

### Project audit

```bash
dev/audit-ai-project.sh
```

Runs a broad non-mutating repo/runtime audit: compile checks, dev script syntax, source tree summary, queue health, materialized state summary, expected systemd user units, legacy guardrails, and dev script executability.

Use verbose mode when investigating details:

```bash
dev/audit-ai-project.sh --verbose
```

### Phone bridge focused check

```bash
dev/check-phone-bridge-live.sh
```

Inspects the live `phone-bridge.service`, runs its installed wrapper with `--once`, and reports raw, processed, and failed phone event queue state.

## Output handling

The live checks and audit save full output under `/tmp` (or `AI_DEV_LOG` when set) and print the log path. They do not access the clipboard.

## Boundary rule

General authority chain:

```text
Observation reads.
Context providers summarize.
Planners and LLMs propose.
Deterministic gates validate.
Bridge services execute narrow known actions.
Durable commitments require review, approval, or a bounded action path.
```

Obsidian/Templater writes only bounded protocol JSON unless explicitly reviewed otherwise:

* `AI/inbox/obsidian/messages/*.json` for text/action intents.
* `AI/inbox/obsidian/actions/*.json` for proposal decisions.

It must not directly mutate TaskNotes, call approval bridges, write `AI/inbox/actions`, launch apps, or run shell commands.


Phone writes only:

* `AI/inbox/actions/*.json` for intentional commands.
* `AI/inbox/from-phone/events/*.json` for passive telemetry.

Desktop services own state, reports, and append-only event logs.

## Cleanup rule

Malformed phone telemetry, especially filenames containing unexpanded Tasker variables, should not remain in processed queues. The live check reports this explicitly:

```text
===== malformed processed phone telemetry =====
none
```

Processed and failed queue listings are intentionally compact by default. Use verbose mode only when investigating.

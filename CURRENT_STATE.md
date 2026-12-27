# Current state

## Verified migration observations — 2026-11-25

- Canonical product development is now in the independent `~/perseverance-ai` repository, branch `main` (called `refactor/task-initiation-boundaries` until 2026-12-24, as in the baselines recorded before then).
- Exact extraction checkpoint: `20bde47210fe7438fd06760e618bc8c8055d5142`, mapped from source `89e07a5f051325ab24b1b60444a5351d3f229ef5` in `~/NixOS-ai-refactor`.
- Extracted root tree and source subtree both equal `5d578d35bd588c9aa8da59208f6159318eebe28f`; 199 commits were retained. Git integrity, independent object administration, clean extraction, and absent remotes were verified.
- Source branch/HEAD/subtree/status were unchanged. No runtime, service, vault, phone, or NixOS deployment change was made.
- Private recovery/provenance records are under `~/.local/state/perseverance-ai/repository-extraction/20261125T213450Z/`; they are not publication artifacts.
- TaskNotes update reported by the user; the current read-only inventory confirms manifest **5.0.5**, enabled in the vault plugin list, with mdbase metadata present. This is not an all-record migration/integrity audit or proof of a currently running plugin.

Foundation adoption was committed as `a291c6a0d5853726dd97e7337c8cb74ac22b6c46`; see [change 0000 evidence](changes/0000-foundation-adoption/EVIDENCE.md). [Change 0001](changes/0001-rebaseline/SPEC.md) is now inventoried with explicit blockers; complete command/method evidence and limitations are in [its evidence record](changes/0001-rebaseline/EVIDENCE.md).

## Verified read-only inventory — 2026-11-25

Baseline at inventory start: branch `refactor/task-initiation-boundaries`, clean tree, HEAD `a291c6a0d5853726dd97e7337c8cb74ac22b6c46`. This inventory changes documentation only, not runtime behavior or user data.

### Standalone verification readiness

- The repository now owns `flake.nix`/`flake.lock`, pinned to nixpkgs `f9a75f41be3a74eab55d3a7679d34ad6cc0da977`. Its realized developer environment reports Python **3.14.8**, pytest **9.1.1**, Hypothesis **6.168.1**, and bubblewrap **0.12.0**.
- Run `nix develop -c bash dev/check.sh` for the complete isolated offline gate. Source is read-only, personal home/runtime state is hidden, networking is disabled, and fixtures use temporary state.
- The broad suite now has **37** scripts (the original 35 plus two Phase 1 suites). Task-initiation fast retains **19** compile checks and **8** scripts; full adds kernel/acceptance/integrity, public quality/manifest acceptance, generated state-machine coverage, and documentation/patch checks.
- Developer runners and affected test paths now resolve from the standalone root and use the selected Python instead of floating Nix invocations. The obsolete host-rebuild helper is retired.
- Current aggregate acceptance **passed on x86_64 Linux**: 121 Python sources compiled, all 37 broad smoke scripts, full task-initiation/public/generated coverage, and doc/patch gates. [Phase 1 evidence](changes/0003-declared-intent/EVIDENCE.md) records the latest run; [change 0002](changes/0002-standalone-portability/EVIDENCE.md) retains earlier portability results.

### Planning source metadata

- Installed Obsidian launcher resolves to package **1.15.1**; no Obsidian process was observed in the scoped listing. TaskNotes manifest is **5.0.5** (`minAppVersion=1.13.1`), enabled in vault configuration.
- TaskNotes settings enable mdbase/Bases and leave API/MCP disabled. Configured tasks live in `TaskNotes/Tasks`.
- Vault `mdbase.yaml` declares **spec_version 0.3.0**. `_mdbase/types/task.md` is version **5**, implementing **tasknotes.task 0.3.0-rc.6**, whose contract file exists.
- The inspected schema permits both date and date-time strings for `due` and `scheduled`; time entries have date-time start/end fields. These are schema facts, not current-now intent or sampled CLI results.
- `mtn` was absent from the ordinary PATH at inventory time. The developer environment now provides pinned **0.2.0-rc.3** and an upstream-backed read-only companion. Synthetic tests establish calendar/timeblock/recurrence/DST behavior; no live migration was rerun or private task bodies exported.

### Observation and service metadata

- No matching ActivityWatch server/watcher process or port-5600 listener was observed. Known user units are not found/inactive; ActivityWatch executables and `awatcher` are not on PATH. The local TOML file has no active settings.
- No matching ActivityWatch addon metadata was found in the inspected Firefox and Zen profiles. Other profiles, Android, installed version, buckets, and canonical-query capability remain unverified.
- Scoped system/user listings found no running AI/coach/Perseverance service. Legacy `ai-action-bridge.path` is not-found/inactive with a dangling store symlink; it was not removed.
- The authoritative main host/user/core/flake source search found no AI/ActivityWatch wiring. This and scoped unit inspection do not prove the absence of every manually launched process.

### Cross-device transport metadata

- System Syncthing is active/running, **v2.1.7**, using the known config/data directory. The unit overrides its GUI listener to **127.0.0.1:8384**; the XML's saved port is not the live address.
- Read-only local API metadata reports the vault sendreceive folder idle with no listed errors, no needed files, and **zero connected remote peers**. This does not establish current phone synchronization.
- Task-initiation inbound stuck/response/receipt and outbound active-card directories were empty; **4** closed-card files and **3** receipt-evidence files remain. Counts are transient metadata, not a fresh end-to-end pass.
- Repository candidate **1.1.2-observable** declares historical Tasker **6.7.6-beta** core-live acceptance but no verified export round trip. The synchronized legacy v3 export header instead says **6.6.20**; neither establishes the installed phone project.
- `adb` is available, but no existing server/listener was observed. It was not started. Current on-device Tasker/Android ActivityWatch state and reconnect/reboot behavior remain unknown.

## Phase 1 — complete (offline and live read-only acceptance)

The [read-only intent interface](docs/tasknotes-intent.md) normalizes pinned upstream task/calendar and native daily-timeblock evidence into Current Situation. It preserves overlaps/uncertainty, deduplicates same-task representations, and respects fresh-session versus newer-plan declarations. Date-only/due-only/unscheduled records do not become current-now intent.

Full isolated regression acceptance passed, including 10 actual collector/CLI tests and 5 grouped pure normalization tests. The reader enforces a read-only/no-network vault boundary, disables persistent upstream cache, refuses recovery journals, propagates incomplete reads, and bounds runtime/output.

Task discovery follows the vault's TaskNotes identification settings (`#task` in frontmatter or body, anywhere outside excluded folders), not only `TaskNotes/Tasks`. Unrelated notes with unparseable frontmatter are skipped only when they provably cannot carry the task marker; malformed task-folder, current-daily, or possibly-tagged notes still fail closed. See [change 0004](changes/0004-task-discovery/EVIDENCE.md).

Live read-only probe (**Europe/Paris**): source complete, **24 tasks** discovered, 5 unrelated malformed notes skipped, no cache written, nothing changed. Intent was `unresolved` because nothing was planned for that instant — a valid answer.

## Phase 2 — desktop observation working (laptop only)

ActivityWatch 0.13.2 (aw-server-rust + awatcher on Hyprland) runs as Home Manager user services from `~/NixOS`, loopback only; the user installed aw-watcher-web 0.6.0 in Zen. See [install evidence](changes/0005-activitywatch-install/EVIDENCE.md).

A read-only adapter reduces recent events to active app, AFK status and browser domain (no titles, URLs or history) and feeds Current Situation's desktop observation; unavailable or stale data never reads as idle. Full isolated gate passed; live probe: desktop fresh/active with app and domain present. See [adapter evidence](changes/0006-activitywatch-observation/EVIDENCE.md).

Not yet done in Phase 2: relating observed app/domain to the planned task (needs real examples, no static productivity labels), Android observation, and comparing against/retiring the legacy coach-daemon path.

## Planning v0 — in use

The user had no plans in TaskNotes and wanted the system to build them from goals, so planning assistance moved ahead of Phase 3 ([ADR 0010](docs/adr/0010-planning-assistance-before-outcome.md)).

- **What it is:** `perseverance-plan` (reached from the home panel's Plan key and from reminders) runs a conversation with a model the user picks: ChatGPT/Codex models through the Codex CLI or Claude models through Claude Code, both sandboxed away from the vault and home.
- **What it may write:** the model only proposes. Accepted tasks are created as new TaskNotes files, and the goals note (`Perseverance/Goals.md`) is replaced only on acceptance.
- **Live:**
  - a goals note was accepted on 2026-11-29 ([Change 0007](changes/0007-planning-v0/EVIDENCE.md));
  - after [change 0012](changes/0012-planner-friction/EVIDENCE.md), the first planner-created task (a 5-minute date-only French speaking task) was accepted on 2026-12-14.

## Launcher reliability — 2026-12-14

There were no planning sessions after 2026-11-29. From 2026-12-05 to 2026-12-14, reminders were dismissed 8 times and opened twice, and 8 runs failed before showing because every launch ran `nix run` on the checkout. [Change 0009](changes/0009-pinned-launcher/SPEC.md) moves Super+I and the reminders to a pinned package in the system generation.

## Next safe unit

[ADR 0011](docs/adr/0011-navigation-before-outcome.md) puts read-only Today navigation (design units 9.1–9.2) ahead of Phase 3, following the [2026-12-12 design](docs/design/2026-12-12/Perseverance-Engineering.md).

- [Change 0010](changes/0010-today-view/EVIDENCE.md): a GTK window that shows what is planned now or today, opens the task note in Obsidian, and can remember one note section. It makes no model calls and no vault writes. Accepted live: Obsidian reached the remembered heading; about 10 s one-time setup.
- [Change 0011](changes/0011-today-shortcut/EVIDENCE.md): Super+I opens that window, which hands over to the planner via Plan / Ctrl+P and falls back to the planner if it cannot start. Live: opens and works; the remaining desktop checks are listed in its evidence.
- [Change 0012](changes/0012-planner-friction/EVIDENCE.md): the planner starts with one header naming the model and a local opening line. It reads and sends nothing until the user's first message, shows the model list only on `/model`, uses the design's shorter prompt, and wraps text. Accepted live; the first planner-created task followed.
- [Change 0013](changes/0013-start-kits/EVIDENCE.md) ([ADR 0012](docs/adr/0012-start-kits.md)): Start kits. The planner can propose a kit for a project using only apps, https links and notes the user named; code resolves each step and the user approves it. In the Today window, Start opens a fresh workspace, moves the kit's already-open apps there and opens every step. It records no outcome. Offline gate and Broadway check passed; live check pending after rebuild.
- [Change 0014](changes/0014-home-panel/EVIDENCE.md) ([ADR 0013](docs/adr/0013-quickshell-home.md)): Super+I toggles a resident Quickshell home panel in the Amber Cathode style; the GTK window is removed. It shows Now and Today, loose ends filtered by available time, and goals with recency from TaskNotes completions and the user's own milestones; Start and Open as before, Let go is local only. No vault writes, no model calls. The desktop bar moved to the same palette (`~/NixOS`). Offline gate, headless panel check and a real-vault render passed; live check pending after rebuild.
- [Change 0015](changes/0015-listen-row/EVIDENCE.md): a Listen row in the home panel plays one user-approved local recording for the moment the user presses. No automatic speech, model or stored history; the recordings and their catalogue stay outside the repository. Offline gate and headless panel check passed; deployed 2026-12-25 on a two-week trial.
- [Change 0016](changes/0016-panel-preview/EVIDENCE.md): `dev/preview.sh` opens the home panel from the checkout beside the installed one, so a change can be tried before it is committed, pushed or deployed. Accepted live.
- [Change 0018](changes/0018-catch/EVIDENCE.md): thoughts caught on the phone or in the panel, each with one short answer through the user's ChatGPT subscription (ADR 0014). Accepted on both devices 2026-12-26; one-week trial from the first rebuild.
- [Change 0019](changes/0019-catch-plans/EVIDENCE.md): a caught thought that is a plan gets a card with its day and time; ADD TO PLAN creates one TaskNotes task, on the laptop or by request from the phone. Accepted live the same day; in `~/NixOS`, awaiting the user's rebuild.
- [Change 0020](changes/0020-plan-view/EVIDENCE.md) ([ADR 0015](docs/adr/0015-keeping-a-day.md)): Plan opens a view in the home panel: the day as a landscape, up to three suggestions, and KEEP THIS DAY, the only step there that writes. It can be undone. The terminal planner stays for the goals note. Accepted live 2026-12-26, installed 2026-12-27; two-week trial from then.
- [Change 0021](changes/0021-evening-close/EVIDENCE.md) ([ADR 0016](docs/adr/0016-marking-tasks-done.md)): the evening closes in the panel: each unfinished task is done, tomorrow or let go with one press, and CLOSE THE DAY writes it, with undo. The first way to finish a task from Perseverance. No model. Accepted live 2026-12-27; it shares the two-week trial of change 0020.
- [Change 0022](changes/0022-goals-and-sections/EVIDENCE.md): headings below a second `#` heading in the goals note are background, not goals. A goal's projects are chosen on home and can be changed; a heading can be marked as not a goal. The user approved the rearranged goals note and asked for the install on 2026-12-27.
- [Change 0023](changes/0023-resume/EVIDENCE.md) ([ADR 0017](docs/adr/0017-return-points.md)): START works for every task and opens only what its kit names. A task can be left with one private line; home shows the last place first with CONTINUE, and the evening close carries the line to the next day. No model, nothing in the vault. Accepted in the preview 2026-12-27; two-week trial from the rebuild.
- [Change 0024](changes/0024-coach-card/EVIDENCE.md) ([ADR 0018](docs/adr/0018-coach-card.md)): START learns which applications a project or task needs, by asking once after a stop, and opens them the next time. A card in the corner stays with the started task, without taking the keyboard, and "I'm stuck" asks ChatGPT for one smaller step. Accepted in the preview 2026-12-27; two-week trial from the rebuild.
- [Change 0025](changes/0025-faster-checks/EVIDENCE.md): the gate and the panel check run side by side and wait for conditions instead of fixed times. `dev/quick.sh` is the check between edits.
- [Change 0026](changes/0026-board-and-honest-checks/EVIDENCE.md): `dev/board.py` lets the user choose between variants and draw on them. The panel check runs the panel as installed, and `desktop.py` has a test.
- [Change 0017](changes/0017-tasknotes-rc7/EVIDENCE.md): the reader accepts the task format of TaskNotes 5.2 (rc.7), to which the vault updated itself on 2026-12-25. Not deployed: the installed panel cannot read the plan until it is.

Phase 3 (deterministic Outcome projection of planned versus done) follows. Model-generated or drift-triggered prompts are not built.

## Target design, not implementation

The [foundation](docs/foundation/02_TARGET_ARCHITECTURE.md) defines TaskNotes/mdbase planning, canonical ActivityWatch observation, separate receptivity, Outcome-before-model sequencing, and future pinned NixOS consumption. [ADR 0009](docs/adr/0009-standalone-foundation.md) takes precedence over conflicting older plans. Documentation adoption does not implement these targets.

## Unresolved dependencies

- Planning model quality is unevaluated; its context (goals, task titles, conversation) goes to OpenAI under the user's ChatGPT plan limits.
- Activity relation to the planned task is not classified yet; observations are factual only.
- ActivityWatch is laptop-only (0.13.2); Android and multi-device sync are out of scope until a 0.14 install is chosen.
- Current phone configuration and live end-to-end transport remain unverified; the configured Syncthing peer was disconnected.
- Pinned NixOS consumption still needs standalone package/tests, explicit service/path selection, activation acceptance, and state-compatible rollback.
- Current Situation is not yet a complete intention–intervention–outcome product loop; legacy outcome summaries do not establish the new Outcome engine or behavioral usefulness.

## Historical snapshot — 2026-08-11

All sections below retain the inherited August checkpoint report. Their “now”, “current”, defaults, accepted directions, and verification results refer to that historical review, not the current machine. They are not freshly rerun certifications and do not override the foundation roadmap. Code/tests remain the implementation authority.

## Repository verification represented by this snapshot

The archived repository was reviewed as source code and documentation:
- all Python sources compiled successfully in the review environment;
- the repository smoke suite and the canonical task-initiation full gate passed in the target Nix environment;
- documentation link/drift checks passed in the reconstructed repository layout;
- no Nix evaluation, NixOS rebuild, systemd service run, live vault mutation, Tasker interaction, Ollama inference, or remote API call was verified in that environment.

Passing smoke tests prove important protocol mechanics. They do not yet prove usefulness in daily life. On 2026-08-11 the target NixOS configuration also built and switched successfully with the task-initiation bridge explicitly enabled at the host level; the three queue path units and retry timer were active, the bridge oneshot returned `success`, and its runtime `AI_DIR` matched the synchronized vault path. This verifies deployment of the accepted core transport but does not substitute for the remaining pre-trial phone hardening or product evaluation.

## Implemented at the August checkpoint

### Safety and authority

- `action-bridge` processes the canonical live action queue with validation, stable-file checks, idempotency records, processing journals, explicit handlers, and conservative replay behavior.
- `ACTION_CAPABILITY_POLICY` inventories named action capabilities alongside the transitional numeric authority level.
- `recovery.target.start` is the first completed default-off named capability migration and requires explicit opt-in.
- `promote_task_proposal` / `promote_proposal` are disabled legacy actions and do not write real TaskNotes.
- Anki task output supports `off` and `propose`; raw legacy direct mode falls back to proposal behavior.

### Obsidian and proposal boundary

- Obsidian ingress, intent planning, proposal actions, approval bridging, reviewed proposal artifacts, and TaskNotes-compatible draft generation are implemented.
- `llm_proposal_contract` rejects direct-execution fields and produces schema-bound proposal packages.
- The current reviewed TaskNotes path reaches deterministic validation:

```text
intent
  -> proposal
  -> explicit decision
  -> reviewed proposal
  -> TaskNotes-compatible draft
  -> deterministic dry-run validation
```

- `tasknotes_apply_validator` verifies approval identity, schemas, forbidden fields, target safety, collisions, and idempotency inputs.
- The final atomic write into real TaskNotes is not implemented.

### Context, interaction, recovery, and outcomes

- `agent_context` and `context_providers` build bounded read-only context snapshots.
- `tasknotes.read_context` is implemented with provenance, freshness, limits, safe-off behavior, and prompt-boundary omission of raw content and absolute roots.
- Interaction lifecycle and projection helpers model active nudges, questions, expiry, clear reasons, and phone interaction state.
- Recovery proposal construction and deterministic proposal gating are implemented.
- Intervention event records, outcome summaries, statistics, and an outcome reporter exist.
- Phone, dialog, session, coach, recovery, intervention, Anki, vault, and planner services/modules exist, with several automatic triggers intentionally disabled.

### Declared intention and observation substrate

The broader companion already has substantial pieces for comparing what the user intended with what appears to be happening:

- Obsidian context can represent bounded task/project/goal/scheduling fields, and explicit session/current-task state already exists;
- `phone-bridge` ingests passive Tasker telemetry separately from intentional action commands; the phone telemetry path supports events such as AnkiDroid open/close;
- ActivityWatch integration supplies desktop active-window and AFK observations;
- `session-manager` compiles task/session policy, including allowed/distracting app/domain/title hints;
- `coach-daemon` already derives bounded desktop alignment states from session policy and ActivityWatch evidence;
- `agent_context` / `context_providers` already aggregate bounded read-only evidence from Obsidian, TaskNotes, ActivityWatch, Anki, interactions, recovery, and interventions.

These substrates now feed an initial **M4A.1 read-only Current Situation foundation** in `current_situation.py`: it can resolve a valid explicit active session, normalize bounded desktop/phone evidence, keep idle/freshness/relation separate, and conservatively recognize strong Anki alignment or advisory matching coach divergence. Its filesystem adapter is bounded and read-only. It is not yet consumed by task initiation and deliberately does not treat the capped Obsidian context snapshot as schedule authority. The repository still lacks the reliable Obsidian schedule/current-plan → Declared Intent producer, fuller cross-device/browser observation inputs, task-initiation Context integration, and later intervention/outcome policy. Browser URL/domain observation is not generally implemented: `browser-bridge` remains a stub, so window/domain relevance must only be used where an actual source provides it.

Intent resolution and task selection are different. Resolving a fresh current schedule/plan that the user already declared is intended near-term work; choosing what the user ought to do or reprioritizing the day remains outside the first sequence.

### Task-initiation kernel skeleton

- XDG-local permission-restricted SQLite (`$XDG_STATE_HOME/perseverance-ai/task-initiation/kernel.sqlite3`) with exactly three private tables (`interactions`, `messages`, `card_index`), `user_version=1`, and `journal_mode=DELETE`.
- `task_initiation_schema.py` is the single SQLite schema authority: version, DDL, expected structural signature, diagnostics, and production validation derive from the same definition; the store owns paths, connections, transactions, and migration rollback.
- Synchronous `BEGIN IMMEDIATE`/`COMMIT`/`ROLLBACK` transaction control; atomic initial Stuck preparation and Shrink/Blocked follow-up Card preparation each commit as one transaction.
- Corruption-checked immutable replay: exact Stuck and Response replay validates owning aggregate, reservation, result, and Card routes without mutation.
- First-response-wins: `BEGIN IMMEDIATE` serializes concurrent writers; exactly one Response commits per Card.
- Owner-only Response reconciliation: `respond` reconciles only the Card owner; explicit fixture-free `reconcile` advances all nonterminal interaction deadlines.
- Deterministic no-model placeholder worker produces validated Context, Proposal, and Card.
- Redacted seven-command CLI (`python -m ai_system.task_initiation_cli`): `init`, `ingest-stuck`, `show`, `list-active`, `respond`, `reconcile`, `check-db`.
- Read-only pre-Outcome baseline reporter (`python -m ai_system.task_initiation_baseline`) derives mechanical trigger/post/response/Start latency and action/revision counts from validated kernel state plus optional immutable Receipt events; task labels are omitted by default. It does not define or persist `task_initiation_outcome.v1`.
- Expected task-initiation failures use one dependency-free taxonomy in `task_initiation_errors.py`; persistence, kernel, and CLI import the same class identities directly.
- Verified through the canonical task-initiation full gate, including deterministic lifecycle, corruption/integrity, schema-signature, dependency-boundary, manifest-backed public acceptance, and bounded generated Hypothesis state-machine checks. Exact command evidence belongs in `workflow/VERIFICATION_LOG.md`. No NixOS rebuild, systemd service, phone, model/provider, live vault mutation, or remote call was exercised.

### Development and verification
- Repository smoke tests cover action processing, context, Obsidian contracts, proposal gates, interaction lifecycle/projection, recovery, sessions, phone/desktop behavior, TaskNotes validation, planner output mechanics, and task initiation. The task-initiation suite owns its own fast and full runners so its test inventory is not duplicated here.
- `dev/run-obsidian-agent-loop.sh` provides an operator/development loop for exercising the Obsidian proposal chain.
- Documentation and patch verification scripts exist under `dev/llm/`.

## Effective repository defaults

The top-level Nix composition currently expresses these defaults:

- local Ollama module enabled;
- Ollama CPU package selected;
- `llm-planner` enabled but its timer disabled;
- `dialog-bridge` enabled but its timer disabled;
- `recovery-trigger` disabled;
- `task-initiation-bridge` is implemented and core live transport is accepted; repository default remains disabled so each live host opts in explicitly;
- `intervention-outcomes` timer enabled;
- `coach-daemon`, phone bridge, Anki bridge, session manager, action bridge, and recovery manager enabled;
- action authority level remains `2` as a transitional coarse guard;
- `ALLOW_RECOVERY_TARGET_START` defaults off;
- Anki task output defaults to `propose`.

These are repository defaults, not proof of the live target-machine configuration.

## Strong current properties

- LLM-facing paths are proposal/review/draft oriented rather than silent-execution paths.
- Real TaskNotes mutation is absent from current AI execution paths.
- Atomic replacement is used for many state and protocol artifacts.
- Action replay is conservative and ambiguous/stale runs can be moved to manual review.
- Passive phone telemetry is separated from intentional action commands.
- Prompt context is bounded and provenance-aware.
- Passive observations are kept distinct from intentional action commands and should remain evidence rather than inferred moral/productivity judgments.
- The implementation is decomposed into narrow, testable components.

## Partial or transitional behavior
- Task-initiation boundary contracts now have six frozen validators: Stuck, Card, Response, Context, Proposal, and Card Receipt v1. Card Receipt was frozen after core real-device transport evidence as one successful Card-notification posting occurrence for a Card; distinct Receipt IDs may represent independent re-posts. It remains transport-only and non-closing. Outcome evidence is still deferred to Milestone 5.

- The deterministic local kernel skeleton plus Tasker/Syncthing transport have passed the core real-device path: phone Stuck publication, Syncthing ingress, bridge processing, Card projection back to the phone, notification Receipt, Start Response, and Card retirement. The shell-backed `1.1.2-observable` scanner removed the earlier `/false` failure and exposes normal scanner exit states. Exact export normalization and several offline/reboot/response-variant hardening cases remain before the real-use trial, but they no longer block Milestone 4. M4A.1 now has a pure/read-only Current Situation foundation over explicit active-session, desktop, and phone evidence; canonical schedule resolution, task-initiation consumption/model-facing context assembly, remote provider integration, Outcome evidence, and real-use evaluation remain unimplemented.
- Named capabilities exist, but numeric action authority and several default-enabled gates remain transitional.
- TaskNotes apply validation exists; real apply, atomic mutation, conflict recovery, and authoritative apply journaling do not.
- Two proposal families still coexist in code. ADR 0008 selects the newer Obsidian proposal/approval/task-draft chain as the direction for future durable proposals and treats the older `llm-planner`/`AI/proposed-tasks` surface as legacy/specialist compatibility pending adaptation or retirement.
- Interaction and outcome records are mechanically useful, but the end-to-end personal learning loop is not canonical.
- Goal IDs and intervention references exist, but values, goals, projects/habits, commitments, sessions, interventions, and outcomes are not yet one first-class hierarchy.
- Cooldowns and TTLs exist, but a holistic attention/receptivity policy is not enforced across all producers.
- JSONL files are evidence logs, not specified crash-safe, writer-serialized, tamper-evident audit records.

## Accepted near-term architecture direction

ADR 0008 accepts a narrow first product loop and target runtime:

- the first loop addresses inability to begin a task the user already declared, including a task deterministically resolved from current user-owned planning state once that projection is implemented;
- Tasker is the first required interaction adapter;
- a deterministic kernel runs on the laptop and owns event lifecycle, queueing, state, validation, and outcomes;
- one remote API provider is used first behind a narrow provider interface;
- model context starts with a code-enforced allowlist rather than whole-vault retrieval;
- Tasker/laptop/API unavailability is handled through bounded queues, retries, idempotency, expiry, and supersession;
- durable tasks, note edits, calendar changes, messages, and consequential actions remain approval-gated;
- real TaskNotes apply is not required for the first loop;
- success is evaluated through start behavior, meaningful engagement, friction, and burden.

This direction is partially implemented. The deterministic local kernel and core target-phone Syncthing/Tasker transport path now work, Card Receipt v1 is frozen, and the safe repository default remains off while the tested host opts in explicitly. Pre-trial phone hardening is still open. M4A.1 adds the first recomputable read-only Current Situation projection, but reliable schedule/current-plan production and task-initiation consumption are still open; production allowlisted model-facing context runtime, remote provider adapter/shadow mode, Outcome evidence, and real-use evaluation also remain.

## Model runtime status

The implemented planner remains Ollama-specific and configured for local models. There is no provider-neutral model adapter or remote API implementation in this repository.

ADR 0008 now establishes the target direction:

- one API provider first behind a narrow adapter;
- local secret ownership;
- schema-bound outputs and deterministic validation;
- data-minimized allowlisted context;
- bounded request, token, latency, retry, expiry, and cost policies;
- no multi-provider router or general autonomous harness in the first loop;
- the old Ollama planner is not the canonical future kernel and may remain only as legacy/specialist code until deliberately adapted or retired.

## Product maturity

The repository currently proves mechanical safety and protocol behavior more strongly than product usefulness.

It does not yet establish through real-use evaluation that interventions reliably:

- reduce time to start;
- select the right next action;
- reduce felt burden or shame;
- recover gracefully after avoidance;
- improve meaningful completion rather than notification interaction alone.

## Do not assume

- Do not assume repository defaults equal the live target-machine state.
- Do not assume roadmap items are implemented.
- Do not assume smoke tests are product evaluations.
- Do not assume JSONL evidence is an authoritative audit trail.
- Do not assume the older proposal surface has already been adapted or retired; ADR 0008 settles the direction for new work, not the current implementation.
- Do not assume a remote API provider is already integrated.
- Do not assume any LLM output may directly execute actions or mutate TaskNotes.

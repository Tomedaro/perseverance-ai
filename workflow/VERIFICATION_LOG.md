# Verification Log

This file records local verification evidence for AI companion project changes.

## Rules

- Do not write "passed" unless the command was actually run locally.
- Record exact commands, not vague summaries.
- Record failures even if they were later fixed.
- If something was not checked, say so explicitly.

## Entry template

```md
## YYYY-MM-DD HH:MM - Task name

- Change:
- Commands run:
  - `command`
- Result:
- Failures:
- Follow-up:
- Human notes:
```

## Entries

## 2026-05-18 15:53 - Add project-local LLM workflow scaffolding

- Change:
  - Added project-local `AGENTS.md`.
  - Added minimal workflow memory files.
  - Added ChatGPT bundle helper.
  - Added docs, patch, typo/drift, and staged verification helper scripts.
- Commands run:
  - `modules/programs/ai/dev/llm/make-docs-tar.sh`
  - `modules/programs/ai/dev/llm/check-markdown-links.sh`
  - `modules/programs/ai/dev/llm/grep-known-typos.sh`
  - `modules/programs/ai/dev/llm/check-ai-docs.sh`
  - `modules/programs/ai/dev/llm/check-llm-patch.sh`
  - `modules/programs/ai/dev/llm/verify-staged-ai.sh`
- Result:
  - Staged AI verification passed.
  - Smoke tests passed.
- Failures:
  - First staged verification failed because `check-llm-patch.sh` used an awk form not accepted by the local awk implementation.
  - Fixed by replacing the awk expression with a portable single-line assignment.
- Follow-up:
  - Existing smoke output includes probable typo `writtento`; leave for a future focused cleanup.
  - Live checks were not run.
- Human notes:
  - Generated ChatGPT bundle is intentionally ignored.

## 2026-05-18 20:15 - Add ChatGPT workflow routing guide

- Change:
  - Added `workflow/CHATGPT_WORKFLOW.md`.
  - Updated `AGENTS.md` to point assistants to the workflow routing guide.
  - Updated `make-docs-tar.sh` so future bundles include the workflow guide.
- Commands run:
  - `modules/programs/ai/dev/llm/check-ai-docs.sh`
  - `modules/programs/ai/dev/llm/check-llm-patch.sh`
  - `modules/programs/ai/dev/llm/verify-staged-ai.sh`
- Result:
  - Docs checks passed.
  - Patch checks passed.
  - Staged AI verification passed.
  - Smoke tests passed.
- Failures:
  - None for this change.
- Follow-up:
  - Existing smoke output still contains pre-existing typo `writtento`; leave for a separate focused task.
  - Live checks were not run.
- Human notes:
  - ChatGPT Project settings were also manually updated with the workflow routing requirement.

## 2026-07-22 - Refresh documentation against current archive

- Change:
  - Updated canonical current-state, architecture, protocols, modules, roadmap, open questions, audit findings, inventory, backlog, and handoff documents.
  - Added `docs/SCHEMA_REGISTRY.md`.
  - Marked the documentation restructure plan as historical.
  - Changed no non-Markdown source/configuration files.
- Commands run in a reconstructed repository layout:
  - `diff -qr ai_original ai_docs_update`
  - `modules/programs/ai/dev/llm/check-ai-docs.sh`
  - attempted sequential execution of `tests/*_smoke.py`
- Result:
  - Diff confirmed only Markdown documentation files changed.
  - Documentation whitespace, link, and typo/drift checks passed.
  - The smoke rerun showed no failure in the first 14 scripts before the external command timeout; the complete suite was not rerun because source code was unchanged.
- Failures:
  - First documentation check found one extra blank line at EOF in `docs/MODULE_REVIEW_REGISTER.md`; it was corrected and the check then passed.
  - Full sequential smoke rerun was interrupted by the review-environment timeout.
- Follow-up:
  - Run the normal full smoke and target-machine checks when applying the documentation patch locally if required by the local contribution policy.
  - Nix evaluation, live services, Tasker, live vault state, model inference, and API integration were not checked.

## 2026-07-22 - Pre-apply documentation patch sanity check

- Change:
  - Reconstructed the expected repository layout from the archived source.
  - Applied the documentation patch in a clean Git worktree.
  - Added this verification record only; no source, test, Nix, or runtime configuration was changed.
- Commands run:
  - `git apply --check /mnt/data/ai-docs-update.patch`
  - `git apply /mnt/data/ai-docs-update.patch`
  - `diff -qr modules/programs/ai /mnt/data/verify_ai_docs/updated`
  - `modules/programs/ai/dev/llm/check-ai-docs.sh`
  - `modules/programs/ai/dev/llm/check-llm-patch.sh`
  - `python3 -m py_compile <all Python files under modules/programs/ai>`
  - all 30 files listed by `modules/programs/ai/dev/run-smoke.sh`, executed with the repository Python path
  - a source-to-registry comparison of all `*.vN` protocol identifiers against `docs/SCHEMA_REGISTRY.md`
- Result:
  - Patch application check passed from the repository root.
  - The patched module tree matched the supplied updated archive exactly before this verification-log entry was added.
  - Only Markdown files differ from the archived source.
  - Documentation whitespace, local-link, typo/drift, dangerous-shell-pattern, and workflow-boundary checks passed.
  - All Python files compiled.
  - All 30 smoke-test files passed. The first aggregate command reached its external timeout after 22 passing files; the remaining eight were then run individually and all passed.
  - The schema registry contains exactly the 44 versioned protocol identifiers found in non-test source, with no missing or extra entries.
- Failures:
  - Applying the patch from inside `modules/programs/ai` fails because patch paths are rooted at `modules/programs/ai/`. It must be applied from the repository root.
  - No source or documentation correctness failure was found.
- Follow-up:
  - Before applying in the real repository, run `git apply --check /path/to/ai-docs-update-v2.patch` from the repository root because local changes after the archived snapshot may create conflicts.
  - Nix evaluation, NixOS rebuild, live services, Tasker, live vault state, Ollama inference, and remote API integration remain unverified.

## 2026-08-02 - Repair task-initiation verification boundary and import ownership

- Change:
  - Replaced cross-test import side effects with a shared test harness.
  - Restored the independent task-initiation integrity/corruption suite.
  - Repaired the manifest-backed M2 public acceptance gate and corrected degraded client-timestamp evidence semantics.
  - Added the canonical task-initiation fast/full runner.
  - Changed kernel and CLI imports so shared errors and policy types come from their owning private module rather than through the store.
  - Added dependency-boundary checks.
- Commands run on the target machine:
  - `nix-shell -p 'python3.withPackages (ps: with ps; [ pytest hypothesis ])' --run 'bash modules/programs/ai/dev/run-task-initiation-tests.sh --full'`
  - `git diff -- flake.lock`
- Result:
  - Contract smoke: 82 passed.
  - Schema-signature smoke: 49 passed.
  - Dependency-boundary smoke: 28 passed.
  - Kernel smoke: 574 passed.
  - Acceptance smoke: 146 passed.
  - Integrity/corruption smoke: 83 passed.
  - Manifest-backed M2 public acceptance: 43 passed.
  - Structural/manual Hypothesis harness: 5 passed, with no skips in the supplied environment.
  - Documentation checks, patch-safety checks, and AI diff whitespace checks passed.
- Failures:
  - An earlier run outside the Nix Python environment stopped before pytest collection because `pytest` was unavailable.
- Follow-up:
  - The structural/manual Hypothesis harness is not generated state-machine exploration; add trustworthy property/stateful coverage before or during higher-risk reducer/store rewrites.
  - Keep the unrelated repository-wide `flake.lock` dependency refresh out of this refactor checkpoint unless reviewed and committed separately.
  - Live services, Tasker, model/provider calls, live vault mutation, and NixOS rebuilds were not exercised.
- Human notes:
  - The broad `flake.lock` update predates this verification work; `nix-shell -p` does not rewrite the lock file.

## 2026-08-10 17:28 - Accept core Tasker transport and preserve pre-Outcome baseline

- Change:
  - Recorded the real-device core Tasker/Syncthing round trip as sufficient to unblock Milestone 4 while keeping unrun reliability cases explicit.
  - Froze `task_initiation_card_receipt.v1` as one successful Card-notification posting occurrence for a Card; Receipt remains transport-only and non-closing. Distinct Receipt IDs for the same Card are valid independent posting evidence; device/surface attribution is not part of v1.
  - Added a read-only `task_initiation_baseline` reporter for mechanical timing/action evidence without defining or freezing `task_initiation_outcome.v1`.
  - Promoted the observable Tasker `1.1.2` candidate and restored the repository integration default for `taskInitiationBridge` to fail-safe off; a live host must opt in explicitly.
  - Updated roadmap/current-state/protocol/registry/evaluation docs to put bounded context first, then one provider in shadow mode before any model-generated Card becomes user-facing.
- Commands run in the reconstructed review repository:
  - `python3 -m py_compile <all Python files under modules/programs/ai/python, modules/programs/ai/tests, and modules/programs/ai/task-initiation-bridge>`
  - `bash modules/programs/ai/dev/run-task-initiation-tests.sh --fast`
  - `python3 -u modules/programs/ai/tests/task_initiation_kernel_smoke.py`
  - `python3 -u modules/programs/ai/tests/task_initiation_acceptance_smoke.py`
  - `python3 -u modules/programs/ai/tests/task_initiation_integrity_smoke.py`
  - `python3 -u modules/programs/ai/tests/task_initiation_bridge_smoke.py`
  - `python3 -u modules/programs/ai/tests/task_initiation_tasker_project_smoke.py`
  - XML parse of `task-initiation-bridge/tasker/operational/candidate/PerseveranceTaskInitiation-Operational-6.7.6-beta-v1.1.2-observable.prj.xml`
  - `node --check` on all 14 embedded Tasker JavaScriptlets
  - SHA-256 comparison between the Tasker candidate and its manifest
  - `git diff --check -- modules/programs/ai`
  - `bash modules/programs/ai/dev/llm/check-ai-docs.sh`
  - `bash modules/programs/ai/dev/llm/check-llm-patch.sh`
- Result:
  - Task-initiation fast suite: errors 26, codec 29, reducer 56, domain 82, schema signature 71, dependency boundary 124, operational Tasker 80, baseline 18; all passed.
  - Kernel smoke: 575 passed.
  - Acceptance smoke: 146 passed.
  - Integrity/corruption smoke: 83 passed.
  - Laptop Tasker/Syncthing bridge: 23 scenarios passed.
  - Tasker calibration/Scene project: 29 passed.
  - Operational Tasker XML parsed; all 14 embedded JavaScriptlets passed `node --check`; manifest SHA-256 matched `f00e0900257b0cbc671834ae9a0d9cfb3cd49588bc10d49b70d8226e13612deb`.
  - AI diff whitespace and patch-safety checks passed. Markdown-link checks passed. The known-typo scanner emitted a pre-existing SQLite compatibility-keyword false-positive warning; the flagged source line is unchanged by this patch.
- Failures:
  - The review environment does not provide Nix, so Nix evaluation/rebuild was not run here.
  - `hypothesis` is not installed in the review environment, so the `--full` state-machine harness was not rerun. The independent deterministic kernel/acceptance/integrity suites above passed.
- Follow-up:
  - Before the two-week Milestone 6 trial, obtain a no-edit Tasker export of the accepted `1.1.2-observable` project and clear or explicitly waive the remaining live Shrink/Blocked/Defer, offline/reconnect, restart/reboot, expiry-presentation, input-bound, response-suppression, and retention/pruning checks.
  - Milestone 4 should begin with the production allowlisted context builder, then one narrow API adapter in shadow mode. Do not add a second model queue, multi-provider router, broad vault RAG, or model execution authority.
- Human-provided target-device evidence:
  - A fresh Stuck request reached the laptop (`processed_stuck: 1`), produced Card `40999224-d3a6-485c-a5ef-2083affe6baf`, returned to the phone and produced a Receipt (`processed_receipts: 1`).
  - Pressing Start produced `processed_responses: 1`; the active Card directory became empty and the same Card appeared under `cards-closed/`.
  - Historical August 5 evidence also showed Stuck processing, Receipt processing, and later expiry reconciliation. These commands/output were supplied from the target machine by the user and were not independently rerun in the review container.

## 2026-08-10 - Independent M3 checkpoint double-check

- Recheck scope:
  - independently re-extracted the supplied `ai(42).zip`, the audited scanner-fix archive, and the M3 checkpoint package;
  - verified the original M3 patch application base rather than assuming it;
  - re-ran the fast task-initiation gate plus bridge and Tasker project smoke tests;
  - re-checked the operational XML and all embedded JavaScriptlets;
  - reviewed baseline timing semantics against the documented Outcome latency formulas and clock domains.
- Corrections made:
  - the earlier `M3-Core-Baseline.patch` is **incremental on top of the audited scanner-fix repository tree** and does not apply directly to the original supplied `ai(42).zip` tree; a cumulative repository-root patch is now generated and verified separately;
  - baseline reporting now includes same-laptop `request_received -> card_issue` latency and same-phone `card_post -> Start` latency; cross-device trigger/transport timing remains explicitly diagnostic unless clock synchronization is known;
  - the baseline smoke now verifies that report collection does not change the kernel database bytes;
  - stale documentation calling Receipt provisional or the laptop kernel future was corrected; contract/registry snapshot dates were advanced to 2026-08-10.
- Recheck results:
  - fast gate: errors 26, codec 29, reducer 56, domain 82, schema signature 71, dependency boundary 124, operational Tasker 80, baseline 23; all passed;
  - bridge: 23 scenarios passed;
  - Tasker calibration/Scene project: 29 passed;
  - operational XML parsed and all 14 embedded JavaScriptlets passed `node --check`;
  - candidate XML SHA-256 remained `f00e0900257b0cbc671834ae9a0d9cfb3cd49588bc10d49b70d8226e13612deb`;
  - Markdown link checker passed; only the unchanged known SQLite compatibility-keyword warning remained.
- Not re-run in this independent pass:
  - the long kernel/acceptance/integrity suites and Hypothesis state machine. Core kernel/reducer code was unchanged by the double-check corrections; the earlier checkpoint verification remains the recorded evidence for those suites, and the target NixOS machine should still run the authoritative `--full` gate before commit.

# 06 — Engineering Governance for OMP / Coding Agents

## 1. Purpose

A capable coding agent should receive **less stale instruction**, not more.

The repository should provide:
- a map;
- invariants;
- current state;
- one scoped change contract;
- mechanical verification.

Do not create a giant universal prompt.

## 2. Repository documentation roles

```text
README.md
  orientation / build / run / reading map

AGENTS.md
  short durable coding-agent contract

docs/foundation/
  stable product + architecture principles

docs/adr/
  accepted architectural decisions

CURRENT_STATE.md
  factual present-tense implementation/deployment state

ROADMAP.md
  phase order and gates, not detailed implementation

changes/<change-id>/SPEC.md
  one approved change: objective, scope, invariants, acceptance

changes/<change-id>/PLAN.md
  implementation steps after design approval

changes/<change-id>/EVIDENCE.md
  commands/results proving completion
```

Avoid copying the same fact into five documents.

## 3. OMP work unit

One OMP work unit should usually be a behavior-sized change that can be verified independently.

### Stage A — Orientation

OMP must:
1. confirm `pwd`, branch, HEAD and worktree state;
2. read `AGENTS.md`;
3. read the relevant foundation/ADR/current-state sections;
4. inspect the exact implementation/tests involved;
5. identify unresolved assumptions.

No writes yet.

### Stage B — Preflight

Produce:
- objective;
- affected files;
- invariants;
- explicit non-goals;
- expected behavior changes;
- test/verification plan;
- risks;
- unresolved questions that materially block correctness.

If the requested scope contradicts foundation/ADR, stop rather than silently "improving" architecture.

### Stage C — Spec

Create/update `changes/<id>/SPEC.md`.

A spec is a contract, not a brainstorm.

Required fields:
- problem;
- desired observable end state;
- inputs/outputs;
- invariants;
- failure behavior;
- scope;
- non-goals;
- acceptance criteria;
- rollback/compatibility note;
- known unknowns.

### Stage D — Implementation

Rules:
- smallest coherent diff;
- tests with or before behavior;
- no drive-by refactor;
- no dependency/framework addition without explicit spec justification;
- no public schema merely for internal convenience;
- no model/network call inside a long DB transaction;
- preserve uncertainty rather than inventing data.

### Stage E — Verification

Layered:
1. targeted unit/smoke;
2. adjacent regression tests;
3. full subsystem gate;
4. repository gate;
5. live read-only probe where relevant;
6. end-to-end acceptance when the behavior crosses devices/processes.

Compilation is not behavioral proof.

### Stage F — Handoff

`EVIDENCE.md` records:
- exact commit/base;
- exact commands;
- exit codes;
- important output;
- changed files;
- known limitations;
- next safe unit.

Leave the repo clean.

## 4. Agent stop rules

OMP must stop and report instead of guessing when:
- source data shape differs materially from fixture/spec;
- a public contract would need unapproved change;
- migration would destroy/overwrite user data unexpectedly;
- acceptance cannot be verified;
- a required external system is unavailable;
- work has expanded into a different phase.

## 5. Phase authority

OMP may **not automatically start the next roadmap phase** after completing one.

Completion means:
- stop;
- present evidence;
- wait for human review.

This prevents "while I was here, I also redesigned..." behavior.

## 6. Documentation discipline

### Stable docs

Foundation docs change rarely and only for a real design decision.

### Current state

`CURRENT_STATE.md` says what exists now. No aspirations.

### Roadmap

`ROADMAP.md` says sequence, entry/exit gates and rationale.

### ADR

Use for decisions expensive to reverse or easy to accidentally violate.

### Change spec

Use for implementation detail likely to become obsolete after the change lands.

## 7. Small AGENTS.md

The root `AGENTS.md` should fit comfortably on one screen or two.

It should contain:
- product one-liner;
- canonical ownership;
- "read these docs";
- core invariants;
- standard verification commands;
- scope/stop rules.

It should not repeat behavioral-science literature or the whole architecture.

## 8. Verification harness

Prefer executable checks over prose reminders.

Examples:
- schema signature tests;
- dependency-boundary tests;
- no-network/no-write tests for projections;
- fixture-based external adapter contracts;
- docs-link/drift checks;
- deterministic replay tests;
- end-to-end acceptance scripts.

If an agent repeatedly makes the same mistake, add a mechanical check before adding three paragraphs to `AGENTS.md`.

## 9. Using stronger models

Do not automatically enlarge work units because a model is smarter.

Use stronger models for:
- better architecture review;
- adversarial edge-case search;
- more reliable bounded implementation;
- code simplification;
- test generation;
- detecting unnecessary components.

The user should still own:
- phase priorities;
- irreversible migrations;
- deployment;
- external credentials;
- goal/behavior policy.

## 10. OMP prompt template

```text
Work only on change <ID>.

Read:
- AGENTS.md
- relevant docs/foundation/*
- CURRENT_STATE.md
- changes/<ID>/SPEC.md
- relevant source/tests

First perform a read-only preflight and report:
1. current HEAD/worktree;
2. your understanding of the observable end state;
3. invariants;
4. exact proposed file scope;
5. validation plan;
6. any material mismatch between repository reality and the spec.

Do not modify files until the preflight is consistent with the spec.

Then implement the smallest coherent change.
Do not broaden scope, start the next roadmap phase, add a framework,
or change public contracts unless SPEC explicitly requires it.

Run targeted + subsystem + repository verification.
Record exact evidence in changes/<ID>/EVIDENCE.md.
Stop after the verified change and leave the worktree clean.
```

## Engineering references

- OpenAI, *Harness engineering: leveraging Codex in an agent-first world*:
  https://openai.com/index/harness-engineering/
- OpenAI, *Iterating Development Workflows with Codex*:
  https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex
- OpenAI, *Run long horizon tasks with Codex*:
  https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
- OpenAI, *Using PLANS.md for multi-hour problem solving*:
  https://developers.openai.com/cookbook/articles/codex_exec_plans
- Anthropic, *Effective harnesses for long-running agents*:
  https://www.anthropic.com/research/effective-harnesses-for-long-running-agents

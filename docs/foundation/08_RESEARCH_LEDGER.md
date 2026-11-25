# 08 — Research Ledger

**Research date:** 2026-11-25

This ledger distinguishes:
- **upstream fact** — capability/version documented by project;
- **research finding** — empirical literature;
- **design inference** — our interpretation for Perseverance.

## A. Upstream technology

### A1 — ActivityWatch

**Fact.** ActivityWatch v0.14.3 was released 2026-11-15. The v0.14 line includes local-first multi-device sync, Android support, browser tracking improvements and AI-oriented/canonical activity support.

**Fact.** `aw-sync` writes each device's data into its own sync-folder area and reads other-device data read-only; the sync folder can be moved with Syncthing.

**Fact.** ActivityWatch recommends canonical events for most data work; canonical events combine multiple sources such as window activity and AFK and support multi-device priority/merging.

**Design inference.** Perseverance should not maintain a parallel passive activity database. It should use bounded canonical/aggregated ActivityWatch data and keep task-relative interpretation in its own Current Situation layer.

Sources:
- https://github.com/ActivityWatch/activitywatch/releases
- https://docs.activitywatch.net/en/latest/changelog.html
- https://docs.activitywatch.net/en/latest/syncing.html
- https://docs.activitywatch.net/en/latest/examples/querying-data.html
- https://docs.activitywatch.net/en/latest/privacy.html

### A2 — TaskNotes / mdbase

**Fact.** Current TaskNotes Obsidian documentation identifies plugin 5.0.3 and a one-note-per-task Markdown model.

**Fact.** `mdbase-tasknotes` (`mtn`) operates directly on Markdown without Obsidian running and supports script/JSON-oriented task access.

**Fact.** TaskNotes app / mdbase Connect is a separate sync path. Current documentation describes TaskNotes v5 collections / mdbase 0.3.

**Design inference.** Use TaskNotes as task/planning authority and `mtn` as an adapter candidate. Do not create a second parser/recurrence engine. Do not introduce mdbase Connect while Syncthing remains the vault-sync authority without a deliberate migration.

Sources:
- https://tasknotes.dev/obsidian/
- https://tasknotes.dev/mdbase-tasknotes-cli/
- https://tasknotes.dev/app/mdbase/
- https://tasknotes.dev/app/getting-started/

### A3 — Super Productivity

**Fact.** Open-source/offline-first personal task manager with a capture → plan-day → focus/time-track → review workflow.

**Design inference.** Reference its flow and focus UX; do not add it as a second task store.

Source:
- https://github.com/super-productivity/super-productivity

### A4 — Taskwarrior

**Fact.** Its project philosophy explicitly prioritizes openness, low friction and low complexity for task capture/list management.

**Design inference.** Adopt the philosophy, not the database.

Source:
- https://taskwarrior.org/docs/philosophy/

### A5 — HPI

**Fact.** HPI is an ecosystem/pattern for accessing heterogeneous personal data through Python modules and powering tools such as Promnesia.

**Design inference.** Keep source weirdness behind adapters. Consider HPI only if the number/diversity of sources makes our small direct adapters costly.

Source:
- https://github.com/karlicoss/HPI

### A6 — Promnesia

**Fact.** Promnesia creates contextual browser history by indexing URLs across browser/files/other sources.

**Design inference.** Potential future source for re-entry/research context, not for real-time "on task?" decisions.

Source:
- https://github.com/karlicoss/promnesia

### A7 — OpenRecall / screenpipe

**Fact.** OpenRecall is an AGPL open-source screenshot-history/search system.

**Fact.** screenpipe captures richer screen/accessibility/audio context locally by default, but its current main project describes itself as source-available under a commercial license and documents nontrivial resource/storage costs.

**Design inference.** Neither belongs in the core sensing path. Evaluate only when a concrete high-value case requires richer evidence than ActivityWatch.

Sources:
- https://github.com/openrecall/openrecall
- https://github.com/screenpipe/screenpipe

## B. Behavioral evidence

### B1 — Progress monitoring

Harkin et al. randomized-progress-monitoring meta-analysis:
- 138 studies;
- N=19,951;
- supports progress monitoring as a mechanism for goal attainment.

Design:
- capture outcome evidence;
- periodically surface meaningful progress;
- do not make manual logging the default.

Source:
https://pubmed.ncbi.nlm.nih.gov/26479070/

### B2 — Implementation intentions

2024 meta-analysis:
- 642 independent tests;
- effects across cognitive/affective/behavioral outcomes varied approximately d=.27–.66;
- contingent if–then format, higher motivation and rehearsal were associated with larger effects.

Design:
- use cue→action planning when a meaningful intention repeatedly fails;
- don't ritualize every task.

Source:
https://doi.org/10.1080/10463283.2024.2334563

### B3 — MCII

2021 meta-analysis:
- 21 studies;
- 24 independent effects;
- N=15,907;
- g≈.336, with publication-bias concerns.

Design:
- optional obstacle→plan repair tool;
- not core UI for every task.

Source:
https://pmc.ncbi.nlm.nih.gov/articles/PMC8149892/

### B4 — Self-concordant goals

2025 systematic review/meta-analysis:
- 77 studies;
- 978 effect sizes;
- supports core self-concordance claim linking autonomous/self-concordant goals with effort, attainment, need satisfaction and well-being.

Design:
- do not blindly optimize every declared task;
- slow review can question whether a goal remains endorsed.

DOI:
10.1037/mot0000366

### B5 — Goal adjustment

2025 meta-analytic review:
- 235 studies;
- 1,421 effect sizes;
- examines disengagement, re-engagement and goal-striving flexibility.

Design:
- repeated failure can justify goal repair/disengagement/re-engagement;
- "never quit" is not the policy.

Source:
https://pubmed.ncbi.nlm.nih.gov/41233533/

### B6 — Procrastination

Longitudinal work links procrastination to intention–action gaps, temporal separation, temptation proximity, attention control, energy regulation and automaticity.

Design:
- reduce temporal/physical activation distance;
- pre-position next actions;
- preserve environmental cues;
- avoid interpreting delay as absent intention.

Source:
https://pubmed.ncbi.nlm.nih.gov/29666590/

### B7 — Choice architecture

Meta-analysis:
- 455 effect sizes from 214 publications;
- N > 2.1 million;
- overall small-to-medium effect;
- decision-structure interventions (including effort/default changes) outperformed some information-oriented categories.

Design:
- reduce option-related effort before adding explanation;
- pre-positioning/resource preparation is a legitimate intervention class.

Source:
https://pmc.ncbi.nlm.nih.gov/articles/PMC8740589/

### B8 — JITAI / receptivity

Recent JITAI review emphasizes:
- vulnerability/opportunity;
- intervention-specific receptivity;
- avoiding unnecessary intervention to reduce burden, fatigue and habituation.

Design:
- Current Situation does not directly emit "notify";
- separate receptivity/burden policy;
- silence is first-class.

Source:
https://pmc.ncbi.nlm.nih.gov/articles/PMC13217361/

### B9 — Personal informatics

Lived Informatics model documents:
- tracking/acting intertwined;
- lapsing and resuming are normal;
- upkeep burden causes abandonment;
- some tracking ends because the user learned enough or goal changed.

Design:
- passive collection where possible;
- easy resumption;
- no shame state;
- less tracking can mean success.

Source:
https://pmc.ncbi.nlm.nih.gov/articles/PMC12435389/

### B10 — Micro-breaks

Meta-analysis found small benefits for vigor/fatigue and no statistically significant overall performance improvement.

Design:
- recovery tools are contextual;
- do not make break reminders a high-frequency core behavior.

Source:
https://pubmed.ncbi.nlm.nih.gov/36044424/

## C. Agentic engineering

### C1 — Repository knowledge as system of record

OpenAI's harness-engineering report explicitly argues for a repository "map" instead of a giant AGENTS instruction manual.

Design:
- short root `AGENTS.md`;
- detailed knowledge in linked docs;
- mechanical checks for repeated failure modes.

Source:
https://openai.com/index/harness-engineering/

### C2 — Long-horizon work

OpenAI guidance uses:
- goals/non-goals;
- hard constraints;
- deliverables;
- "done when";
- milestone validation;
- status/decision evidence.

Anthropic reports success from:
- incremental feature-sized work;
- clean end state;
- progress artifact;
- end-to-end testing.

Design:
- one change spec at a time;
- OMP stops after verified work unit;
- evidence is durable.

Sources:
- https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
- https://developers.openai.com/cookbook/articles/codex_exec_plans
- https://www.anthropic.com/research/effective-harnesses-for-long-running-agents

### C3 — More capable models, less prompt bloat

OpenAI's 2026 guidance explicitly recommends revisiting accumulated prompting/scaffolding as models become more capable.

Design:
- do not preserve old prompt complexity merely because it once helped;
- remove instructions after mechanical checks or architecture make them unnecessary.

Source:
https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra

## D. Evidence limitations

- Meta-analytic averages do not predict one person's effect size.
- Many behavioral studies are domain-specific and short-term.
- A digital helper introduces interruption and surveillance costs that intervention studies may not capture.
- Observational activity is an imperfect proxy for goal progress.
- Personalization from one person's history is vulnerable to confounding and nonstationarity.
- Therefore the system must retain uncertainty and perform real-use N-of-1 evaluation.

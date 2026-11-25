# 07 — Repository Extraction and Development Topology

## Decision

Canonical product development moves from:

```text
~/NixOS-ai-refactor/modules/programs/ai
```

to:

```text
~/perseverance-ai
```

This is a **development-ownership change**, not an immediate production deployment rewrite.

## Why

The current location couples two distinct concerns:

```text
Perseverance product development
        vs
NixOS host configuration/deployment
```

This creates:
- overly broad repository context for coding agents;
- temptation to mix product changes with host configuration;
- harder independent testing/release history;
- unclear ownership of project docs;
- unnecessary NixOS rebuild coupling.

Standalone development creates a cleaner unit while preserving Nix as the deployment mechanism.

## Safety principle

Do not combine these operations:

1. Git-history extraction;
2. code-layout refactor;
3. NixOS integration rewrite;
4. dependency upgrades;
5. runtime deployment.

Do one at a time.

## Step 1 — history-preserving extraction

Use `git filter-repo` in a disposable clone.

The existing NixOS repo is not rewritten.

The new root is the history of:

```text
modules/programs/ai/
```

GitHub's documented approach for making a subdirectory the new repository root is `git filter-repo --subdirectory-filter`.

A provided script, `extract-perseverance-ai.sh`, implements this conservatively.

### Expected result

```text
~/perseverance-ai/
  <contents formerly under modules/programs/ai/>
```

The extraction verifies that the source subtree tree object equals the new repo root tree object at the extraction point.

## Step 2 — freeze the old development copy

After extraction and verification:

- `~/perseverance-ai` becomes canonical for new product development.
- Do not immediately delete `modules/programs/ai` from NixOS.
- Treat it as the currently deployed/frozen implementation until standalone packaging/integration is proven.
- Do not develop both copies in parallel.

A temporary duplicate is safer than mixing extraction and deployment changes.

## Step 3 — add foundation docs to standalone repo

Target documentation shape:

```text
~/perseverance-ai/
  README.md
  AGENTS.md
  CURRENT_STATE.md
  ROADMAP.md

  docs/
    foundation/
      PRODUCT_CHARTER.md
      BEHAVIORAL_FOUNDATION.md
      TARGET_ARCHITECTURE.md
      PRODUCT_LOOPS_UX.md
      OSS_REUSE_STRATEGY.md
      RESEARCH_LEDGER.md
      DECISIONS.md

    adr/
    changes/
```

Do not immediately rename every existing source directory. First establish a clean extracted baseline.

## Step 4 — re-baseline

Before new implementation, inventory:

```text
Git HEAD / tests
Python/runtime dependencies
TaskNotes version + mdbase format
Obsidian version
ActivityWatch version
ActivityWatch watchers/buckets
Tasker operational project version
Syncthing paths
NixOS deployment units/options
```

This produces the first standalone `CURRENT_STATE.md`.

## Step 5 — standalone developer environment

Goal:

```text
cd ~/perseverance-ai
<one command>
→ development/test environment
```

Nix remains useful here.

Prefer a repository-owned flake/dev shell or equivalent rather than assuming the entire NixOS configuration repo is present.

The development environment should provide:
- Python + test dependencies;
- `mtn` when adopted;
- ActivityWatch client dependency when adopted;
- linters/checkers used by gates;
- scripts required by verification.

## Step 6 — thin NixOS integration

Only after standalone tests work.

Desired direction:

```text
NixOS config
   ↓
thin module / flake input / package reference
   ↓
Perseverance package/services from standalone repo
```

Exact mechanism should be chosen after inspecting the current NixOS flake/module topology.

Do **not** hard-code an impure `/home/daniil/...` path as the permanent architecture.

For local development a local flake/path input may be useful, but production/reproducible deployment should pin a Git revision or otherwise use a content-addressed source.

## Step 7 — delete old embedded product copy

Only when:
- standalone package passes tests;
- NixOS consumes the standalone source;
- live service acceptance passes;
- rollback is available.

Then remove the old embedded implementation in a separate NixOS commit.

## Initial standalone layout

Do not over-restructure on day one.

Preserve familiar paths first:

```text
python/ai_system/
tests/
dev/
docs/
workflow/
task-initiation-bridge/
phone-bridge/
session-manager/
coach-daemon/
...
```

Later, as obsolete components are retired, the tree can simplify around real domains.

## Recommended future domain shape

This is directional, not an immediate refactor:

```text
perseverance-ai/
  src/perseverance/
    intent/
    observation/
    situation/
    intervention/
    outcome/
    transport/

  integrations/
    tasknotes/
    activitywatch/
    tasker/
    anki/

  tests/
  nix/
  docs/
```

Do not perform this rename until functional boundaries are actually stable.

## Git extraction reference

GitHub:
https://docs.github.com/en/get-started/using-git/splitting-a-subfolder-out-into-a-new-repository

`git-filter-repo`:
https://github.com/newren/git-filter-repo

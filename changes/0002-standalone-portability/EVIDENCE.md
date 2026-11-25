# Change 0002 — Standalone development portability evidence

## Baseline and scope

Baseline: `6300fb48d1e7a04e2f0c206ccc11c3c9c6a792a7` on `refactor/task-initiation-boundaries`.
The user approved proceeding from the read-only inventory into standalone developer/test portability.

Scope: repository-owned environment and offline gate; existing developer scripts, test paths, documentation, and retirement of the obsolete host-rebuild helper. No product Python/Nix service module, Tasker artifact, schema, live service, phone, or personal-vault changes.

## Pinned environment

`nix flake lock path:/home/daniil/perseverance-ai` created the repository lockfile.
`nix develop path:/home/daniil/perseverance-ai -c bash -c 'python3 --version; python3 -c "import pytest, hypothesis; print(\"pytest\", pytest.__version__, \"hypothesis\", hypothesis.__version__)"; bwrap --version'` completed successfully:

- Python 3.14.8
- pytest 9.1.1
- Hypothesis 6.168.1
- bubblewrap 0.12.0

nixpkgs revision: `f9a75f41be3a74eab55d3a7679d34ad6cc0da977`.
Locked source narHash: `sha256-Wojg9lIH/hDH91iDVH2/EPw8oDSpxjxhXONbU1yf4Zg=`.
Dependency realization fetched/built the developer closure; this is not a user-profile or system activation.

## Offline acceptance boundary

`dev/check.sh` runs existing broad smoke and full task-initiation tiers through bubblewrap. It makes the source read-only, hides `/home` except this checkout, uses fresh `/tmp`/XDG directories, hides `/run` and `/var`, clears the inherited environment, and unshares network/PID namespaces. The original NixOS checkouts, personal vault, desktop sockets, and live services are unavailable to the suite.

The broad runner retains its 35-script inventory and syntax-checks all project Python without writing bytecode. Existing fast/full/public/state-machine/doc gates remain the canonical tiers. Tests keep real temporary fixtures; no fake monorepo hierarchy or source symlinks are introduced.

## Results

Executed on **x86_64 Linux**:

```bash
nix develop path:/home/daniil/perseverance-ai -c bash dev/check.sh
```

Exit **0**, ending with `Standalone offline verification: PASS`.
The explicit `path:` URL includes newly created flake files before their first commit; after adoption the ordinary `nix develop -c bash dev/check.sh` interface uses the same repository-owned environment.

| Exercised gate | Observed result |
| --- | --- |
| Python syntax compilation | 116 project source files compiled without source-tree bytecode writes |
| Broad smoke inventory | All 35 scripts passed |
| Task-initiation fast | All configured compile/script checks passed, including schema/dependency/Tasker/baseline checks |
| Kernel contracts | 575 checks passed; zero failed/skipped |
| Lifecycle/persistence acceptance | 146 checks passed; zero failed/skipped |
| Integrity cases | 83 checks passed; zero failed/skipped |
| Public quality and manifest acceptance | Quality passed; 43 declared/collected pytest cases, all passed |
| Generated state machine | Configured Hypothesis suite passed |
| Documentation links | 87 Markdown files checked; passed |
| Documentation/patch/whitespace gates | Passed |

The drift scanner emitted its existing nonfatal warning for SQLite's `kwargs["autocommit"] = sqlite3.LEGACY_TRANSACTION_CONTROL`. No production code was changed or warning suppressed.

After the aggregate gate, the targeted shell syntax command completed successfully:

```bash
nix develop path:/home/daniil/perseverance-ai -c bash -c \
  'set -euo pipefail; count=0; for script in dev/*.sh dev/llm/*.sh; do bash -n "$script"; count=$((count + 1)); done; printf "Shell syntax: PASS (%s scripts)\n" "$count"'
```

Observed `Shell syntax: PASS (15 scripts)`. Live diagnostics were not invoked against personal state.

## Limits and rollback

This unit does not prove TaskNotes/mtn/ActivityWatch/phone compatibility or deploy any product service. The Linux development shell is declared for x86_64 and aarch64; only **x86_64** execution was exercised. Dependency acquisition can require network before entering the offline test sandbox.

Reverting this isolated tooling/documentation change restores the previous developer interface. No application-state migration is involved. The next product/integration unit requires its own approved spec.

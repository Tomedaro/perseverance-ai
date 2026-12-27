# Development guide

## Ownership and reading order

Develop product code in this standalone repository, not the embedded NixOS copies.
Read [AGENTS.md](AGENTS.md), the [charter](docs/foundation/00_PRODUCT_CHARTER.md), [target architecture](docs/foundation/02_TARGET_ARCHITECTURE.md), [current state](CURRENT_STATE.md), [roadmap](ROADMAP.md), and the approved `changes/<id>/SPEC.md`.

[ADR 0009](docs/adr/0009-standalone-foundation.md) defines precedence. Inherited workflows, broad extension proposals, and ADR 0008's older sequencing do not authorize work outside the active spec.

## One unit at a time

1. Orient read-only: repository identity, current work, exact source/tests, relevant contracts, and unresolved assumptions.
2. Record observable end state, file scope, invariants, failure behavior, acceptance, and rollback in the change spec.
3. Implement the smallest coherent diff. Preserve user work; no drive-by dependency/framework additions.
4. Verify the changed behavior and adjacent consumer-visible risks using isolated inputs.
5. Record exact commands, outcomes, limitations, and the next safe unit in `changes/<id>/EVIDENCE.md`.
6. Commit only the unit's changes, using selective commit tooling when available. Stop for review.

## Pinned development and verification

From this checkout on Linux:

```bash
nix develop -c bash dev/check.sh
```

`flake.lock` fixes nixpkgs and the Python/pytest/Hypothesis/tool closure. The repository's pinned mtn package adds the same upstream mdbase/model implementation used by Phase 1; timezone data is included. Initial Nix realization can download dependencies; the tests themselves run without external network access.
The aggregate gate uses bubblewrap to mount this checkout read-only, hide the personal home and runtime sockets, and provide disposable temporary/XDG state. It retains the original 35 broad smoke scripts and adds two Phase 1 suites, plus task-initiation fast/full, manifest-backed public acceptance, generated state-machine coverage, and documentation/patch gates. Namespace support is required; isolation failure is a failure, not a reason to silently run against personal state.

Between edits, run `bash dev/quick.sh [SECTION…]`: the tests that use a changed file, and the named sections of the panel check (`states walk listen catch plan close goals resume coach`; all of them when the panel changed and none is named). A line that starts with `NOTHING CHECKS` names changed files without a test. Before a commit, run `bash dev/quick.sh --all`: the gate and the whole panel check, in a little over a minute. When a check fails, its pictures and logs are in `/tmp/perseverance-panel`.

Decisions about looks, behaviour or direction go to the user as a board: write `board.json` and the variants (its shape is at the top of `dev/board.html`) in a folder under `chatgpt-bundles/`, which Git ignores, and run `python3 dev/board.py FOLDER`. It prints `ANSWER <file>` when the user presses Send; the drawings are HTML pages next to that file. Offer variants that differ in idea, not in shade, and let them work rather than show them.

In the panel check, never add a fixed pause for something the panel does, nor a pixel position for a button. Use `settled`, `keys` and `click LABEL`: pauses made the check slow, and positions broke it whenever something moved.

To try the home panel as it is in this checkout, run `bash dev/preview.sh` in a terminal. It needs no commit, push or rebuild, and the installed panel (Super+I) keeps running beside it. Saving a QML file reloads the preview; saved Python applies at the next action. Restart it after changing the flake or the TaskNotes reader. It works on your real plan: Start, Open, Let go, Add to plan and Keep this day act as usual. While it is open, it answers caught thoughts itself and pauses the installed service. Preview a visible change before pushing it. See [change 0016](changes/0016-panel-preview/SPEC.md).

For interactive development, run `nix develop`. Narrower existing entry points are:

```bash
bash dev/run-smoke.sh
bash dev/run-task-initiation-tests.sh --fast
bash dev/run-task-initiation-tests.sh --full
bash dev/run-m2-public.sh
bash dev/llm/check-ai-docs.sh
```

These direct commands use the selected shell Python; they do not fetch floating packages or copy output to the clipboard. Prefer the aggregate gate for acceptance because it enforces isolation around all subprocesses.
Compile/cache output belongs in temporary state, not source. The full public acceptance runner disables pytest's source-tree cache.
Live diagnostics and operator helpers remain explicit tools and are not part of offline acceptance. Host rebuilding belongs to the separate NixOS consumer; no standalone rebuild helper is provided.

See [change 0002](changes/0002-standalone-portability/SPEC.md) for scope and its [evidence](changes/0002-standalone-portability/EVIDENCE.md) for observed results. The earlier [documentation-adoption check](changes/0000-foundation-adoption/EVIDENCE.md) and [inventory](changes/0001-rebaseline/EVIDENCE.md) remain historical evidence, not current test certifications.

For the explicit read-only planning interface and its independent vault mount boundary, see [TaskNotes declared intent](docs/tasknotes-intent.md). Its [Phase 1 evidence](changes/0003-declared-intent/EVIDENCE.md) is separate from historical portability acceptance; synthetic fixture reads are part of the offline gate, while any real-vault summary probe is an explicit operator action.

## Runtime and protocol boundaries

- Models propose; ordinary code owns state, persistence, authority, and effects.
- No silent TaskNotes/goal/schedule mutation or unauthorized live action.
- TaskNotes is planning authority, not a model execution backend.
- Current Situation and Outcome are deterministic projections; uncertainty is represented.
- Observation, intent resolution, receptivity, and action selection remain separate.
- Any public contract change requires explicit scope and migration of every producer/consumer.
- No live user data, credentials, raw activity exports, or personal task bodies in evidence fixtures.

See [SAFETY_MODEL.md](SAFETY_MODEL.md), [PROTOCOLS.md](PROTOCOLS.md), and [schema registry](docs/SCHEMA_REGISTRY.md) for inherited implementation contracts; the foundation sets future direction without pretending existing behavior has changed.

## Documentation roles

- `README.md`: orientation and current usability limits.
- `docs/foundation/`: accepted stable product/design baseline.
- `docs/adr/`: accepted decisions and explicit supersession.
- `CURRENT_STATE.md`: verified current facts, historical facts, targets, and unknowns kept distinct.
- `ROADMAP.md`: phase order and gates, not implementation claims.
- `changes/<id>/SPEC.md`: one approved work contract.
- `changes/<id>/EVIDENCE.md`: observed proof and limitations.

Preserve historical evidence as historical. Do not duplicate one changing fact into every design document.

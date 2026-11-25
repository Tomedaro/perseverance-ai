# Change 0001 — Read-only standalone re-baseline

## Scope and completion

Approved by the user's instruction to proceed after foundation adoption.
Inventory complete with explicit blockers; this is not operational acceptance or deployment readiness.

- Baseline: branch `refactor/task-initiation-boundaries`, HEAD `a291c6a0d5853726dd97e7337c8cb74ac22b6c46`.
- Initial `git status --short --branch` showed a clean tree; `git log -1 --oneline` identified the foundation-adoption commit.
- Expected writes: this evidence file and `CURRENT_STATE.md` only. The prepared SPEC remains unchanged as the work contract.
- No Python/Nix/Tasker/test/script edits, installs, upgrades, service changes, NixOS builds/switches, model calls, queue processing, vault writes, or phone changes.
- No product tests were run. The canonical entry points have known structural blockers, and the broad runner has additional clipboard/network/cache effects. No reduced suite was substituted for full baseline acceptance.

## 1. Offline verification and dependencies

Source inspection, not test execution:

| Entry point | Observed inventory or behavior | Blocker |
| --- | --- | --- |
| `dev/run-smoke.sh` | 35 explicitly listed smoke scripts, then task-initiation fast tier | Root paths and PYTHONPATH use `modules/programs/ai`; floating `nix shell nixpkgs#python3`; compile outputs; log and clipboard write on exit |
| `dev/run-task-initiation-tests.sh --fast` | 19 temporary compile checks and 8 script tests | Lines 4–11 reject any root other than `$REPO_ROOT/modules/programs/ai` |
| `dev/run-task-initiation-tests.sh --full` | Fast tier plus kernel/acceptance/integrity, public acceptance, generated state machine, doc/patch gates, scoped whitespace check | Same root guard; requires pytest and Hypothesis; nested doc gates still use monorepo paths |
| `dev/run-m2-public.sh` | AST quality gate plus manifest-backed public pytest acceptance | Not a replacement for the full gate; requires pytest and must be included in portability acceptance |
| `dev/llm/check-ai-docs.sh` | Links, drift patterns, scoped whitespace | Hard-coded former subtree and nested script paths |

Current PATH Python is 3.14.10. `importlib.util.find_spec` returned false for `pytest`, `hypothesis`, and `yaml` in that interpreter; this does not claim the packages are absent from every possible Nix environment.

The broad smoke list count was independently parsed from the actual runner: 35 paths at lines 60–94. The fast compile list is 19 entries at lines 58–76; its executed script list is 8 entries at lines 78–85. These are inventory counts, not pass counts.

`tests/task_initiation_acceptance_smoke.py` uses project-relative Python imports and temporary SQLite fixtures; it is a plausible individual contract test after reviewing its full safety behavior. It was not used as a narrower substitute for canonical baseline acceptance.

### Next implementation gate

A separate portability spec should pin a standalone development environment, retarget every affected canonical runner/test/doc caller, preserve the full behavioral regression inventory and fast/full/public/state-machine coverage, and isolate tests from live state/network/clipboard. Existing source-text/ownership checks must be reviewed as implementation-contract checks, not confused with consumer-visible behavior. Do not weaken coverage to declare the move successful.

## 2. TaskNotes / Obsidian / mdbase

Only plugin/configuration/schema metadata was inspected; task bodies were not read or exported.

- Installed Obsidian executable resolves to a Nix store package named **obsidian-1.15.1**. This is package-path evidence, not a newly launched runtime probe. No Obsidian process was observed by the scoped process-name listing.
- TaskNotes plugin manifest: **5.0.5**, `minAppVersion=1.13.1`.
- `tasknotes` is present in the vault's `community-plugins.json`: enabled in configuration, not proof of a currently running plugin.
- Settings: `enableMdbaseSpec=true`, `enableBases=true`, `enableAPI=false`, `enableMCP=false`.
- Configured task folder: `<vault>/TaskNotes/Tasks`; archive folder: `<vault>/TaskNotes/Archive`.
- `<vault>/mdbase.yaml` exists and declares **spec_version 0.3.0**.
- `<vault>/_mdbase/types/task.md` exists, type version **5**, and implements **tasknotes.task 0.3.0-rc.6**.
- `<vault>/_mdbase/contracts/tasknotes.task/0.3.0-rc.6.md` and application/settings contract/type metadata exist. This is stronger than manifest-only evidence, but it is not an all-record migration/integrity audit.
- `mtn` was not found on PATH. No mdbase/tasknotes-named top-level Nix store entries were found by the scoped name search. No CLI was installed or executed.

Observed schema fragments, not fabricated CLI output or sampled personal records:

```yaml
due:
  anyOf:
    - type: string
      format: date
    - type: string
      format: date-time
scheduled:
  anyOf:
    - type: string
      format: date
    - type: string
      format: date-time
timeEntries:
  type: array
  items:
    type: object
```

The task type further specifies time-entry `startTime`/`endTime` as date-time strings, optional description as string, and duration as integer. Selected configured field mappings are identity mappings for `id`, `title`, `status`, `due`, `scheduled`, `recurrence`, `timeEntries`, and `projects`. Storage metadata includes snake-case recurrence fields while the normalized record contract uses camelCase; adapter code must consume the contract/CLI view rather than assuming raw frontmatter names.

### Open adapter prerequisites

- No actual `mtn` version or JSON result is available. Unscheduled/date-only/timed/due-only/timeblock/recurrence CLI fixtures remain **unverified**, not guessed from the YAML schema.
- Calendar settings include timeblocking controls, but no timeblock record schema/output was established from the inspected mdbase metadata. The existence of a UI option does not prove adapter semantics.
- The installed plugin/schema combination must be checked against the pinned CLI version and read-command behavior under a later spec.
- Do not rerun TaskNotes migration or enable its API/MCP to fill these gaps opportunistically.

## 3. ActivityWatch / browser / ambient activity

Current runtime observations:

- `aw-server`, `aw-server-rust`, `awatcher`, `aw-watcher-afk`, `aw-watcher-window`, and `aw-qt` were not found on PATH.
- Scoped process-name queries found no matching server/watchers.
- User unit metadata for `aw-server-rust`, `awatcher`, `aw-server`, `aw-watcher-afk`, and `aw-watcher-window` returned `LoadState=not-found`, `ActiveState=inactive`, `MainPID=0`.
- No localhost TCP listener on port 5600 was observed. No server event, bucket, or query endpoint was called.
- Scoped top-level Nix store name search found no activitywatch/aw-server/aw-watcher package names. This is not a system-wide proof of absence.
- The local `aw-server-rust/config.toml` parses to no active TOML settings; its comments do not establish a running configuration.
- Firefox and Zen's inspected existing `extensions.json` files contained no addon whose ID/name matched ActivityWatch or aw-watcher. This is scoped installed-extension metadata, not proof across every profile/browser.

Source-level facts, not deployment:

- The inherited `activitywatch/default.nix` provides aw-server-rust/awatcher integration.
- A scoped search of the authoritative main NixOS host/user/core/flake source found no ActivityWatch or AI-bundle references in those locations.
- The target architecture calls for ActivityWatch 0.14+ canonical evidence; no installed version, bucket inventory, AFK/browser event stream, Android observation, or canonical-query capability was verified here.

### Next observation gate

A later installation/integration spec must choose and pin a distribution compatible with Wayland and the desired canonical-query feature set, prove desktop/AFK/browser evidence, then evaluate Android/sync behavior. No observation adapter should treat a missing or stale source as a confident activity judgment. No raw history export is required for that work.

## 4. Syncthing and phone transport

### Live desktop transport

- System `syncthing.service` is active/running as user `daniil`; executable source is a Nix store **syncthing-2.1.7** package.
- Unit arguments use `~/.config/syncthing` for both config and data and explicitly override the GUI address to `127.0.0.1:8384`.
- The XML's saved GUI address is `127.0.0.1:42243`; the unit override explains the observed 8384 listener. The saved value alone is not the live address.
- A read-only authenticated loopback GET to `/rest/system/version` returned **v2.1.7**.
- The known vault folder is configured `sendreceive`, with two configured devices. Read-only `/rest/db/status` reported `state=idle`, no listed errors/pull errors, and `needFiles=0`, `needBytes=0` at observation.
- `/rest/system/connections` reported one remote connection entry, **zero connected peers**. Idle/local need-zero is not proof of current phone synchronization while the peer is disconnected.

The GUI key was read into process memory solely to authorize local GET requests; it was never printed or persisted in evidence. No API mutation was performed, and device IDs/names were not exported.

### Queue metadata only

Known root: `<vault>/AI`, transported by the existing vault sync folder.

| Relative directory | Direct regular files observed |
| --- | ---: |
| `inbox/task-initiation/stuck` | 0 |
| `inbox/task-initiation/responses` | 0 |
| `inbox/task-initiation/receipts` | 0 |
| `outbox/to-phone/task-initiation/cards` | 0 |
| `outbox/to-phone/task-initiation/cards-closed` | 4 |
| `events/task-initiation-transport/receipts` | 3 |

The inspected task-initiation processed/failed stuck/response/receipt directories also had zero direct files. These are transient directory counts, not evidence that end-to-end transport currently works; record bodies and identifiers were not inspected.

### Tasker evidence and uncertainty

- Repository candidate manifest: artifact **1.1.2-observable**, Tasker **6.7.6-beta**, `status=core-live-accepted-roundtrip-pending`, `live_core_round_trip_verified=true`, `round_trip_verified=false`, `repository_bridge_state=safe-default-off`.
- These are **historical artifact declarations**, not freshly rerun phone acceptance.
- The synchronized legacy `AI/tasker/import/PerseveranceAI-v3.prj.xml` has TaskerData header `tv=6.6.20`; that is a different export artifact and does not identify the currently installed phone project/app version.
- `adb` is available, but no existing adb process/server listener was observed. `adb devices` was deliberately not run because it would start a daemon; no device authorization/configuration was changed.
- Current on-device Tasker project, Android ActivityWatch, permissions, foreground service reliability, queue location, and reconnect/reboot behavior remain **unverified**.

## 5. Live service/deployment discrepancy

- System `home-manager-daniil.service` is active/exited; Syncthing is active/running.
- Scoped system/user unit listings found no running AI/coach/Perseverance/ActivityWatch service. This does not rule out every manually launched process or unrelatedly named unit.
- User `ai-action-bridge.path` is `not-found`/inactive; its legacy configuration symlink points to a missing Nix store target. No cleanup was attempted.
- The inspected authoritative main Singularity host/user/core/flake source contains no AI-bundle wiring. Historical refactor `hosts/Default` deployment is not current operational evidence.
- The standalone tree retains its historical Nix service modules. Importing the aggregate bundle can enable multiple default services and must not be used as a harmless extraction check.

## 6. Evidence methods and exact probe families

All commands below were read-only. Python scripts printed selected metadata only rather than full configs/credentials/personal records.

- `git -C /home/daniil/perseverance-ai status --short --branch`
- `git -C /home/daniil/perseverance-ai log -1 --oneline`
- File inspection of the SPEC, AGENTS, CURRENT_STATE header, canonical runners, public-gate/test setup, and the listed schema/manifest metadata.
- `command -v` for `mtn`, ActivityWatch executables, and `adb`; `readlink -f` of the installed Obsidian launcher.
- Python `json` selection from TaskNotes manifest/settings/enabled-plugin list, repository Tasker manifest, and ActivityWatch addon metadata in the two known browser profiles.
- Python indentation-bounded metadata extraction from `mdbase.yaml`, task type, and task contract; no YAML parser/tool installation and no task-document reads.
- Python `importlib.util.find_spec` for pytest/Hypothesis/YAML; static regex inventory count from `dev/run-smoke.sh`.
- `ps -eo pid=,comm=` filtered for relevant names; `pgrep -x adb`; `ss -ltnp` / `ss -ltn` restricted to relevant listener results.
- `systemctl --user list-units --all --no-pager --plain` and scoped `list-unit-files`; corresponding system unit listings.
- `systemctl --user show aw-server-rust.service awatcher.service aw-server.service aw-watcher-afk.service aw-watcher-window.service -p Id -p LoadState -p ActiveState -p SubState -p MainPID -p FragmentPath`
- `systemctl show syncthing.service -p FragmentPath -p User -p ExecStart -p MainPID`
- Python `xml.etree.ElementTree` selected the relevant Syncthing folder path/type/device count and GUI address, not device identifiers or keys.
- Python `urllib.request` made only loopback GET requests to `/rest/system/version`, `/rest/system/connections`, and `/rest/db/status?folder=<configured-folder-id>`; outputs were restricted to version, connected-peer counts, and folder status counters.
- Directory-only/list/count inspection of mdbase metadata and known transport roots; Tasker XML inspection restricted to the opening TaskerData attributes and byte size.
- Scoped Nix source search for activity/AI wiring in the authoritative main host/user/core/flake paths. No evaluation or activation.

## 7. Dependency decisions

| Next unit | Ready input | Blocking prerequisite / acceptance |
| --- | --- | --- |
| Standalone development portability | Exact extraction, original runner inventory, known monorepo guards | New bounded spec; pinned Python/pytest/Hypothesis environment; migrate all affected callers and prove full offline gates without live effects |
| TaskNotes/mtn adapter | Plugin 5.0.5 enabled in config; spec 0.3.0; task contract 0.3.0-rc.6; date/date-time schema | Pin/evaluate compatible read-only CLI; capture sanitized actual output shapes, including timeblocks/recurrence/DST semantics |
| ActivityWatch adapter | Target owner and absent current runtime clearly identified | Separately approved distribution/install; canonical-query and Wayland/AFK/browser evidence before adapter acceptance |
| Phone transport acceptance | Historical repo artifact, existing queue directories, live desktop Syncthing | Identify actual on-device version/config; connected peer; bounded callback/offline/reboot acceptance without duplicate queue consumers |
| Pinned NixOS consumption | Standalone ownership and historical module source | Standalone package/tests, explicit service/path selection, reviewed activation and state-compatible rollback |
| Outcome and deterministic loop | Historical kernel and Current Situation foundation | Trustworthy intent/observation, receipt-versus-start semantics, deterministic unknown/conflict handling; no model prerequisite |

Recommended next safe implementation unit: **standalone development/test portability**, not reinstalling the entire historical AI bundle or creating adapters against guessed output formats. No next-phase implementation has started.

## 8. Documentation verification

Python Eval cell **Verifying scoped rebaseline documentation** completed normally:

```text
PASS: exactly two approved documentation paths; no source/test/config changes
PASS: 5 local Markdown link targets; both documents whitespace-clean
PASS: version/uncertainty/test limitations consistent; current versus historical evidence explicit
```

The checker inspected the candidate patch from the selective commit tool, resolved local inline Markdown path targets, checked newline/trailing-whitespace properties, and checked explicit state classifications and consistency of the recorded versions/limitations. It did not query external URLs, verify heading anchors, run product tests, or repeat live probes. No permanent test or throwaway script was added.

# Operational Tasker audit — 1.1.2-observable

## Status

Core real-device transport accepted for development progression. Exact
Tasker-export round-trip and reliability hardening remain pending before the
real-use trial.

## What this revision fixes

- removes all Tasker `listFiles()` calls from the operational project;
- requires Card-directory read and search permission before enumeration;
- distinguishes missing/unavailable/empty Card directories;
- keeps current phone projection on directory-access errors;
- validates regular non-symlink Card and closed-marker files;
- makes all normal scanner exit branches observable;
- includes the actual validation failure reason in the user-facing diagnostic;
- makes `Open Card` rescan before consulting Card globals;
- adds last-scan and expiry information to Diagnostics.

## Evidence already obtained

On the target Tasker `6.7.6-beta` phone and laptop/Syncthing bridge:

- phone Stuck publication succeeded;
- Stuck reached the laptop and `processed_stuck` became `1`;
- a Card was projected back through Syncthing;
- Tasker posted the Card and a Receipt reached the laptop;
- a Start Response reached the bridge and `processed_responses` became `1`;
- the active Card disappeared and the same Card ID appeared under
  `cards-closed/`;
- the earlier `/false` scanner failure did not recur in this path.

The repository verification log must not claim unperformed live cases. Shrink,
Blocked, Defer, offline response, Tasker restart, Android reboot, local expiry
presentation, and exact export normalization remain explicit pre-trial
hardening items unless separately evidenced.

## Architectural decisions

- `task_initiation_card_receipt.v1` is frozen as **one successful Card
  notification-post occurrence** for a Card.
- Receipt does not close a Card and remains transport evidence outside kernel
  persistence for now. Distinct Receipt IDs for the same Card are valid
  independent posting evidence; the current Tasker adapter normally emits one.
- Device/surface attribution is intentionally absent from v1. If later needed,
  use a new contract/version or separate transport metadata.
- No countdown executor is enabled in the current Tasker project. The Card
  field is authorization only; any future countdown must remain local and have
  no TaskNotes/action/session/recovery/app-launch side effects.
- Repository default is `taskInitiationBridge.enable = false`; a live machine
  opts in explicitly.

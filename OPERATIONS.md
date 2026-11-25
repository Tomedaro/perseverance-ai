# Operations

## Current boundary

The standalone source repository has been extracted; no deployment change was made.
Do not interpret inherited service modules or historical success reports as proof that those services currently run.

NixOS host maintenance remains in its separate repository. The obsolete standalone host-rebuild helper has been retired; importing the aggregate default-enabled AI module is not an extraction or offline-test check.

## Safe inspection

[Change 0001 evidence](changes/0001-rebaseline/EVIDENCE.md) records the completed read-only inventory and unresolved prerequisites.
Inspect versions, paths, unit metadata, bounded interface shapes, and queue configuration only.
If the phone, ActivityWatch, `mtn`, or another source cannot be inspected safely, record the missing evidence and its downstream gate.

No service enable/disable, package upgrade, TaskNotes migration, NixOS rebuild/switch, phone configuration change, or real queue processing is authorized by the inventory.
Do not export task bodies, raw activity histories, credentials, or personal URLs into Git/chat.

## Diagnostics and rollback

The inherited live diagnostics can have explicitly mutating modes. Review their source and path assumptions before using them; they are not standalone offline acceptance commands.
Prefer synthetic fixtures, temporary vaults/state, and read-only metadata.
Never run two queue consumers against the same live transport for comparison.

Exact extraction provenance and private recovery artifacts remain outside this repository under the local repository-extraction state directory. They include shared NixOS history and ignored local files; do not publish them.

Documentation adoption can be reverted independently. Future deployment must have an explicit, state-compatible rollback plan; reverting source does not restore changed application data.

See [current state](CURRENT_STATE.md), [development](DEVELOPMENT.md), and [foundation extraction policy](docs/foundation/07_REPOSITORY_EXTRACTION.md).

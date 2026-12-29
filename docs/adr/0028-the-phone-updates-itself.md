# ADR 0028 — The phone takes new versions by itself, and its Obsidian follows the laptop

## Status

Accepted, 2026-12-29, by the user: "making the updates to the phone app without my engagement or with minimal one", and Obsidian on the phone should accommodate the new folders. On 30 December his phone took the first release by itself and changed Obsidian's settings, but its report did not come; the second release brought it, without an import.

## Context

Every change meant deleting a project in Tasker and importing it again, for three projects. Tasker has no way to import a project by itself. But most changes are to pages and scripts, which are only text. And `.obsidian` does not sync, so after the vault got its rooms the phone kept writing to folders that are gone.

## Decision

- **One project instead of three.** It carries every page and script, so it works without a release.
- **The laptop publishes the pages and scripts as one signed file in the synced vault.** The phone checks the signature on its own copy and keeps that where only Tasker can write. So nobody who can write into the vault, such as another app with access to files, can make Tasker run something. The key never leaves the laptop. An older version is refused.
- **What does the checking cannot be replaced this way,** nor the tasks, the profiles, the catch screen and the saving of a thought. A change to those asks for an import, once, in a message.
- **Obsidian's settings on the phone are changed by Tasker** where they name folders that moved, and where new, daily and template notes go. The house and its signs are installed and switched on. The first state of each file is kept. After a setting has been seen in place it is his: what he changes on the phone stays.
- **Only after the new folders have arrived,** so that a phone in the middle of a sync does not make the old ones again.
- **The phone leaves one note about itself:** its version, what went wrong, which Perseverance profiles are switched on, and which setting files changed. No content of a setting.

## Consequences

- A new version works from the second time a screen is opened: the first opening fetches it.
- A page that does not come up is left out the next time, and the one from the project is shown.
- Losing the key costs one import.

# Change 0017 — evidence

## 2026-12-25

- **Cause:** the vault's TaskNotes files, task type and rc.7 contract all date from 14:57. A diff of the vault's rc.6 and rc.7 contracts shows only the zoneless date-times and version text.
- **Same data:** on a scratch copy of the real vault, the reader returned identical data for all 25 tasks whether its type said rc.6 (unchanged reader) or rc.7 (this change).
- **Gate:** `nix develop -c bash dev/check.sh` passed, with new cases for rc.7, a zoneless time in Europe/Paris, and an unknown rc.8.
- **Real vault:** the built engine reads it completely again.

Not deployed. Until it is, the installed panel shows the read error.

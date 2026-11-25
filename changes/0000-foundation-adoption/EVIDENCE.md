# Change 0000 — Foundation adoption evidence

## Baseline and scope

- Standalone extraction checkpoint: `20bde47210fe7438fd06760e618bc8c8055d5142`.
- Original source checkpoint: `89e07a5f051325ab24b1b60444a5351d3f229ef5`.
- Foundation archive SHA-256: `5056360ea0b7fe019912683efd2655e9b56904c390e65abf4aa5f2f4d01f1f64`.
- User approved continuation from extraction into foundation adoption.
- Product Python/Nix/Tasker, scripts, tests, state paths, public contracts, and runtime behavior are outside this unit.

## Verification

Executed the Python Eval cell **Verifying foundation documentation adoption**; it completed normally with these results:

```text
PASS: candidate scope: 26 documentation/license/ignore paths; no runtime/scripts/tests
PASS: 28 archive checksums; 11 foundation documents byte-identical
PASS: upstream MIT notice retained verbatim
PASS: 64 scoped local Markdown link targets; whitespace in 26 files
PASS: current/historical/target/unknown distinctions, ADR precedence, Outcome/trial/model sequencing, short agent map
```

The scoped checker used Python `tarfile`, `hashlib`, `pathlib`, `re`, and `urllib.parse`:

- Parsed the exact candidate patch returned by `commit.draft(...).diff()` and required its paths to equal the nine approved existing files, six approved new metadata/change files, and eleven foundation files. No runtime/script/test path was included.
- Compared every supplied SHA256SUMS entry against its archive member.
- Compared each installed `docs/foundation/*.md` byte-for-byte against `repo-layout/docs/foundation/` in the verified archive.
- Compared LICENSE byte-for-byte with the source repository's MIT notice.
- Resolved inline local Markdown link paths relative to their document, excluding fenced examples/external URLs/fragments, and required every target to exist inside this repository. This checks path targets, not external URLs or heading anchors.
- Required newline-terminated files without trailing spaces/tabs.
- Checked explicit current/target/unresolved/historical state sections, ADR 0008 supersession, Outcome → trial → model phase order, and an agent map of at most 50 lines.

The updated orientation and roadmap link to the prepared read-only next spec. This unit did not run that inventory. Verification used in-memory Python, not a permanent new test runner or product test; there is no throwaway script to retain.

## Limitations

Inherited `dev/llm/check-ai-docs.sh` and `check-markdown-links.sh` require `modules/programs/ai`. They were inspected, not executed or changed. Product tests, builds, live integration probes, and deployment were not run in this documentation unit.

TaskNotes 5.0.5 is a prior manifest observation, not proof of enabled state, schema conversion, or mtn compatibility. The next read-only inventory remains unexecuted.

## Next safe unit

Review and approve [change 0001](../0001-rebaseline/SPEC.md). Record metadata and explicit missing prerequisites; do not opportunistically repair portability, install adapters, or deploy.

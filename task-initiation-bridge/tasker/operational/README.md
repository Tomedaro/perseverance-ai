# Operational Tasker project

This directory contains the phone-side project for the Tasker/Syncthing
first task-initiation loop.

The current artifact is:

```text
candidate/PerseveranceTaskInitiation-Operational-6.7.6-beta-v1.1.2-observable.prj.xml
```

It targets Tasker `6.7.6-beta` and incorporates the compatibility fix for the
spurious `/storage/emulated/.../false` failure that occurred when the original
scanner used `listFiles(dir, false)`.

The current scanner:

- contains no `listFiles()` calls;
- enumerates visible Card entries through a non-root local shell action;
- distinguishes missing/unreadable directories from a readable empty directory;
- preserves current phone state on directory-access failure;
- validates one regular, non-symlink UUID Card file and one optional closed marker;
- exposes empty/expired/closed/already-answered/invalid branches instead of
  silently failing;
- makes `Open Card` rescan before deciding that no Card is actionable;
- records the last scan epoch in Diagnostics.

## Live status

Core real-device transport has been exercised with the target phone and laptop:

```text
Tasker Stuck
  -> Syncthing
  -> bridge processed_stuck=1
  -> Card projection
  -> Tasker notification
  -> Receipt
  -> Start Response
  -> bridge processed_responses=1
  -> Card retired to cards-closed
```

That evidence is sufficient to unblock model/context work. It is **not** a
claim that every reliability case has been live-tested. The export round-trip
of this exact `1.1.2-observable` artifact, offline/reboot recovery, and the
remaining response variants are retained as pre-trial hardening rather than as
blockers for Milestone 4.

The repository deployment default is fail-safe: `taskInitiationBridge.enable`
is false. A live host that uses this adapter must opt in explicitly.

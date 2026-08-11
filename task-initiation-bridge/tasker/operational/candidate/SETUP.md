# Perseverance Task Initiation — Tasker 6.7.6-beta

This is the phone-side UI and queue client for the Tasker–Syncthing task-initiation bridge.

## Safety and scope

The imported project contains:

- 15 named tasks
- 3 profiles
- 1 native Scene V2 scene
- no plugins
- no network actions
- no root actions
- no Accessibility requirement
- no overlay permission
- no executable code loaded from the synchronized vault

The synchronized Obsidian `AI` directory is used only for immutable JSON transport files.

## Before importing

1. Keep the laptop bridge disabled until phone setup is complete.
2. In Tasker, temporarily turn Tasker off.
3. Import `PerseveranceTaskInitiation-Operational-6.7.6-beta-v1.1.2-observable.prj.xml` as a **project**.
4. Inspect the project. It should contain exactly the inventory listed below.
5. Turn Tasker back on.

### Expected task inventory

- PAI TI Setup
- PAI TI Self Test
- PAI TI Queue Stuck
- PAI TI Scan Cards
- PAI TI Notify Card
- PAI TI Open Card
- PAI TI Respond Start
- PAI TI Respond Shrink
- PAI TI Respond Blocked
- PAI TI Respond Defer
- PAI TI Cancel Card UI
- PAI TI Diagnostics
- PAI TI Boot Scan
- PAI TI Safe Mode
- PAI TI Scene Host

### Expected profiles

- PAI TI Card Directory Changed
- PAI TI Device Booted
- PAI TI Notification Clicked

### Expected scene

- PAI TI Card

## Initial setup

1. Manually run `PAI TI Setup`.
2. Paste the absolute Android path to the synchronized **AI directory**, not merely the vault root.

Example only:

```text
/storage/emulated/0/Documents/Obsidian/MyVault/AI
```

Use the path that Syncthing and Obsidian actually use on your phone.

The setup task will:

- create/check the five transport directories;
- test hidden-partial plus atomic-rename publication;
- store the root in `%PaiTiRoot`;
- set `%PaiTiReady` to `1`;
- refresh the Card directory profile;
- scan for an already synchronized Card.

3. Run `PAI TI Self Test`.
4. Run `PAI TI Diagnostics` and confirm the root is correct.

## Quick Settings tile

Use one of Tasker's first three built-in Quick Settings tiles so no generated beta action is required.

In Tasker:

1. Open **Preferences → Action → Quick Settings Tasks**.
2. Assign a Tasker tile's short click to `PAI TI Queue Stuck`.
3. Assign its long click to `PAI TI Open Card`.
4. Optionally assign double click to `PAI TI Diagnostics`.
5. In Android's Quick Settings editor, add that Tasker tile.

The short click is the important one. Android does not allow the long-click task while the device is locked.

## UI behaviour

### Fast response surface

- Tap notification body: Start
- Notification button 1: Shrink
- Notification button 2: Blocked
- Notification button 3: Defer

### Expanded Scene V2 surface

Run `PAI TI Open Card` from the Quick Settings long click, a Tasker shortcut, or the Tasker UI.

The Scene provides Start, Shrink, Blocked, and Defer. Shrink and Blocked ask for a short detail before writing the Response.

The permanent notification remains the authoritative fallback if the beta Scene fails.

## Optional home-screen shortcuts

Create Tasker task shortcuts for:

- `PAI TI Queue Stuck`
- `PAI TI Open Card`

Widget V2 is intentionally not serialized in this candidate. Its exact 6.7.6-beta export should be calibrated separately after the core project round-trip succeeds.

## Android and GrapheneOS reliability

Give Tasker and Syncthing permission to run in the background. Review:

- notification permission;
- file access to the Obsidian/Syncthing directory;
- battery usage / background execution;
- behaviour after reboot;
- behaviour with the display off.

No Accessibility, Draw Over Other Apps, root, Shizuku, or notification-listener permission is required by this project.

## Enable the laptop bridge

After `PAI TI Self Test` passes, enable the Nix module. If it is already enabled for this controlled test, leave it enabled only until acceptance is complete:

```nix
my.ai.taskInitiationBridge.enable = true;
```

Rebuild using your normal workflow, then check:

```bash
systemctl --user status ai-task-initiation-stuck.path
systemctl --user status ai-task-initiation-responses.path
systemctl --user status ai-task-initiation-receipts.path
systemctl --user status ai-task-initiation-bridge.timer

journalctl --user -u ai-task-initiation-bridge.service -f
```

## Live acceptance sequence

Core Stuck → Card → Receipt → Start → closed-Card transport has been observed on the target devices. The remaining steps below are pre-trial hardening and should be recorded when actually exercised; do not infer them from the core pass.


1. Disable network connectivity on the phone.
2. Tap the Stuck tile.
3. Confirm an immutable JSON file appears locally under:

```text
AI/inbox/task-initiation/stuck/
```

4. Restore connectivity and wait for Syncthing.
5. Confirm one Card appears under:

```text
AI/outbox/to-phone/task-initiation/cards/
```

6. Confirm one permanent notification appears.
7. Open the Scene and inspect the task label and tiny start.
8. Test Start.
9. Repeat with fresh Cards for Shrink, Blocked, and Defer.
10. Confirm a written Response immediately suppresses the phone UI even while offline.
11. Restart Tasker and confirm the already-answered Card is not shown again.
12. Reboot Android and confirm an unanswered Card is restored after storage becomes ready.
13. Allow a Card to expire and confirm it becomes non-actionable.
14. Resynchronize old Card files and confirm closed markers prevent resurrection.

## Failure recovery

- Run `PAI TI Diagnostics` for queue counts and current phone state.
- Run `PAI TI Safe Mode` to disable processing and cancel the current UI.
- Run `PAI TI Setup` again to revalidate the root and re-enable processing.

The tasks refuse to overwrite an existing queue file. JSON publication uses a hidden `.partial` file followed by a same-filesystem `mv` to the final immutable filename.

## Required round-trip verification

After successful import **without editing the project**:

1. Export the whole `Perseverance Task Initiation` project from Tasker.
2. Upload the exported `.prj.xml` for semantic comparison.

The Scene V2 action has already been round-tripped on Tasker 6.7.6-beta. Core live transport has been exercised, but this exact revision still needs one no-edit Tasker export for semantic normalization comparison before the exported form is treated as canonical.

## 6.7.6-beta scanner compatibility revision

This candidate is revision `1.1.2-observable`.

It was produced after the original operational project reached the laptop,
generated a Card successfully, and then Tasker reported a spurious path ending
in `/false` while `PAI TI Scan Cards` called `listFiles(dir, false)`.

The revision does not use Tasker's `listFiles()` JavaScript function. It uses a
local shell enumeration with explicit sentinels instead:

- `PAI_DIR_OK` for a readable/searchable directory;
- `PAI_DIR_MISSING` when the directory is absent;
- `PAI_DIR_UNREADABLE` when it cannot be read or searched.

A missing or unreadable Card directory preserves the current phone projection
instead of treating the condition as an empty queue.

### Test this revision

1. Explicitly enable the laptop bridge on the live host for the controlled test; the repository default remains off.
2. Remove or disable the previously imported operational project to avoid two
   projects reacting to the same directory.
3. Import
   `PerseveranceTaskInitiation-Operational-6.7.6-beta-v1.1.2-observable.prj.xml`.
4. Run `PAI TI Setup` again and enter the same synchronized `AI` directory.
5. Run `PAI TI Self Test`. `Project version` should show
   `1.1.2-observable`; `Current Card state — none` is valid.
6. Confirm that exactly one UUID-named Card JSON is present in
   `AI/outbox/to-phone/task-initiation/cards/`.
7. Run `PAI TI Scan Cards` manually.
8. Confirm that the notification appears and no path ending in `/false` is
   reported.
9. Test one response using a fresh Card.
10. Export the whole project from Tasker without further edits and preserve the
    export for semantic round-trip comparison.

If the scanner reports `Card directory unavailable`, run `PAI TI Diagnostics`
and verify the root and Android file permissions. Do not delete the Card or
clear Tasker globals merely to make the error disappear.

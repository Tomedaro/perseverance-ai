# Change 0016 — evidence

Approved by the user on 2026-12-25.

## Offline, 2026-12-25

1. **Deployed packages:** the `panel`, `home` and `listen` derivation paths are identical before and after the change.
2. **End to end:** `dev/preview.sh` ran from a scratch copy, in a pseudo-terminal on headless Sway, with the real engines and read-only views of the real plan. Screenshots showed:
   - the panel open after start;
   - a saved QML label, with the panel back by itself about two seconds after the save;
   - hidden, then shown again by Enter, with a label changed in saved Python;
   - a QML error in the terminal and in Quickshell's own notice, with the last working panel still there;
   - the panel back after the fix.

   Ctrl+C ended it with no process left.
3. **Gate:** `nix develop -c bash dev/check.sh` passed. ShellCheck reports nothing for the script.

## Findings

- `quickshell ipc call` exits 0 even when it did nothing ("Target not found", "Not ready to accept queries yet"). The preview treats only an empty answer as success.
- `quickshell ipc call perseverance show` runs the CLI's own `show` command. It needs `call -- perseverance show`.
- After a reload, the panel took between about half a second and two seconds to accept calls.

## Not yet observed

- The preview on the live session, beside the installed panel.

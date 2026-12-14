# Change 0009 — evidence

## Implementation (`~/NixOS`)

- `flake.nix`: input `perseverance-ai.url = "git+file:///home/daniil/perseverance-ai"`, locked to `1ebd199a84903f8e95ba7c3b454e60a87fd762a3` with the repository's own nixpkgs `f9a75f41be3a74eab55d3a7679d34ad6cc0da977` (lock node `nixpkgs_8`).
- `hosts/Singularity/default.nix` passes `perseverancePlanPackage` (the input's `packages.<system>.plan`). `users/daniil/default.nix` passes it to `modules/services/perseverance`.
- `modules/services/perseverance/default.nix`: `perseverance-open` and both reminder `ExecStart` lines run `${planPackage}/bin/perseverance-plan`. The package is added to `home.packages`. Timers, the Super+I binding, the window class and the 75-minute start timeout (60-minute notification wait) are unchanged.

## Verification, 2026-12-14

- `nix build .#nixosConfigurations.Singularity.config.system.build.toplevel` succeeded: `nixos-system-Singularity-27.05.20261201.c555305`, 2 min 5 s. The working-tree lock also contains the user's own uncommitted input updates; nixpkgs stays at the running `c555305`.
- Generated units: `ExecStart=/nix/store/…-perseverance-plan/bin/perseverance-plan --remind morning|evening --open perseverance-open`. `perseverance-open` executes the same store path inside kitty. No generated Perseverance unit or script contains `nix run`.
- `perseverance-plan` is in the system closure (`nix-store -qR`), so the live generation is its garbage-collection root.
- Offline run: `unshare -rn` (loopback only) with `perseverance-plan --remind morning` at 19:0x printed `skipped` and exited 0 in 0.22 s. The planning state directory was unchanged.

## First activation, 2026-12-14

The user's `rebuild` failed at 19:23. The 19:00 evening reminder was still running: it was the old `nix run` unit, waiting on its notification. Home Manager's `sd-switch` restarted the changed unit and waited for the oneshot to finish, so `home-manager-daniil.service` timed out after 5 minutes, twice. Each restart showed the evening notification again. The system part was test-activated; no boot entry was added.

Fix: the reminder units set `X-SwitchMethod=keep-old` (supported by the pinned Home Manager option and `sd-switch` 0.6.4). A running reminder finishes on its old definition; the new one applies at the next timer run. Verification: with the evening reminder still running (PID 128773), the rebuilt Home Manager generation activated as the user in 0.46 s and logged `Keeping old units: perseverance-remind-evening.service`. The reminder kept its PID. The generated unit contains `X-SwitchMethod=keep-old`.

## Second activation, 2026-12-14

The user reported `rebuild` succeeded. Observed afterwards: the current system is a new generation (`system-509-link`), `home-manager-daniil.service` is active, and both reminder units run `…-perseverance-plan/bin/perseverance-plan --remind …`.

## Not yet observed

A timer firing under the new units, and Super+I opening the planner with no evaluation or download, including while offline.

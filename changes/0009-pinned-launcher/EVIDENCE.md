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

## Not yet observed

Activation needs `sudo` (run `rebuild`). After that, still to observe: a timer firing and Super+I opening the planner with no evaluation or download, including while offline.

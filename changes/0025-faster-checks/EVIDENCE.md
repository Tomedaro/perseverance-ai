# Change 0025 — evidence

Measured on the user's laptop (8 threads), 2026-12-27.

| Check | Before | After |
|---|---|---|
| Panel check, all sections | 266 s | 53 to 69 s |
| Panel check, one section | 52 to 60 s, with a script made for the occasion | 9 to 27 s |
| Gate | about 150 s | 36 s |
| Both, before a commit | 419 s | 73 s |

- **Repeated:** after the last change to its waits, the panel check passed five times out of five, once while the whole gate ran beside it.
- **Broken on purpose:** a workspace that is not saved, a button with another label, and a line that is not forgotten. Each was found by the section or test responsible for it.
- **Found on the way:** virtual keyboards that come and go lose keys on a busy machine. The check now keeps one connected.

## Not covered

- System builds in `~/NixOS`, which take two to three minutes for every install.
- Real Hyprland in a virtual machine, which was set up by hand twice for change 0024 and is not in the repository.

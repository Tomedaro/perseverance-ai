#!/usr/bin/env bash
# Tries the house (obsidian/house) in the installed Obsidian, on a made-up vault: own profile, display and bus, no window
# on the user's screen. Not part of the gate, which has no Obsidian.
#   house-check.sh OUTPUT_DIR            the whole check; pictures land in OUTPUT_DIR
#   house-check.sh OUTPUT_DIR VAULT JS   the plugin on a copy of VAULT, then run JS with the driver (for a look by hand)
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
if [[ ${HOUSE_IN_NIX:-} != 1 ]]; then
  export HOUSE_IN_NIX=1
  exec nix shell --inputs-from "$root" nixpkgs#sway nixpkgs#nodejs nixpkgs#dbus -c bash "$0" "$@"
fi
out=$(mkdir -p "${1:?usage: house-check.sh OUTPUT_DIR [VAULT JS]}" && cd "$1" && pwd)
tmp=$(mktemp -d); chmod 700 "$tmp"
stop() { kill "${obs:-}" "${sway:-}" 2>/dev/null || true; pkill -f -- "--user-data-dir=$tmp/profile" 2>/dev/null || true; sleep .5; for p in $(pgrep -u "$USER" .); do if grep -qzxF "XDG_RUNTIME_DIR=$tmp/run" "/proc/$p/environ" 2>/dev/null; then kill "$p" 2>/dev/null || true; fi; done; rm -r -- "$tmp" 2>/dev/null || { sleep 1; rm -r -- "$tmp"; }; }
trap stop EXIT
mkdir -p "$tmp/profile" "$tmp/run" "$tmp/config" "$tmp/vault"; chmod 700 "$tmp/run"
if [[ $# -ge 3 ]]; then cp -a "$2/." "$tmp/vault"; mkdir -p "$tmp/vault/.obsidian"; else node "$root/tests/house/check.mjs" make "$tmp/vault"; fi
mkdir -p "$tmp/vault/.obsidian/plugins/perseverance-house"; cp "$root"/obsidian/house/{manifest.json,main.js,styles.css} "$tmp/vault/.obsidian/plugins/perseverance-house/"
printf '{"vaults":{"0123456789abcdef":{"path":"%s","ts":1,"open":true}},"updateDisabled":true}' "$tmp/vault" >"$tmp/profile/obsidian.json"
export XDG_RUNTIME_DIR=$tmp/run XDG_CONFIG_HOME=$tmp/config XDG_CACHE_HOME=$tmp/cache XDG_DATA_HOME=$tmp/data
unset WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE
echo 'output HEADLESS-1 resolution 1500x950 scale 1' >"$tmp/sway"
WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman sway -c "$tmp/sway" >"$out/sway.log" 2>&1 & sway=$!
for _ in {1..100}; do socket=$(find "$tmp/run" -maxdepth 1 -name 'wayland-*' -type s | head -1); [[ -z $socket ]] || break; sleep .1; done
export WAYLAND_DISPLAY=${socket##*/}
port=$((20000 + RANDOM % 20000))
dbus-run-session -- obsidian --ozone-platform=wayland --disable-gpu --remote-debugging-port=$port --user-data-dir="$tmp/profile" >"$out/obsidian.log" 2>&1 & obs=$!
if [[ $# -ge 3 ]]; then HOUSE_PORT=$port HOUSE_VAULT=$tmp/vault HOUSE_OUT=$out node "$3"; else HOUSE_PORT=$port HOUSE_VAULT=$tmp/vault HOUSE_OUT=$out node "$root/tests/house/check.mjs"; fi

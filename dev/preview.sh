#!/usr/bin/env bash
# Open the home panel from this checkout, beside the installed one (change 0016).
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
if [[ ${PREVIEW_IN_NIX:-} != 1 ]]; then
  export PREVIEW_IN_NIX=1 PERSEVERANCE_CHECKOUT=$root
  exec nix run "$root#preview-env" -- bash "$root/dev/preview.sh"
fi
config=$root/quickshell/home

# Same size as the installed panel.
scale=$(systemctl --user show -P Environment perseverance-panel.service 2>/dev/null \
  | tr ' ' '\n' | sed -n 's/^QT_SCALE_FACTOR=//p') || true
[[ -z $scale ]] || export QT_SCALE_FACTOR=$scale

# quickshell ipc exits 0 even when the panel is missing or not ready; only an empty answer means it was
# done. Without "--" it would take `show` for its own subcommand.
call() { local answer; answer=$(quickshell ipc -p "$config" call -- perseverance "$1" 2>&1) && [[ -z $answer ]]; }
# After a reload the old panel can still answer for about half a second, hence the second show.
open() {
  for _ in {1..100}; do
    if call show; then sleep 1; call show || true; return; fi
    sleep .1
  done
  echo "The preview did not open. Press Enter to try again."
}

exec {log}< <(exec quickshell --no-color --no-duplicate -p "$config" 2>&1)
panel=$!
# The installed service would answer new thoughts first, with the installed engine.
installed=(perseverance-catch.path perseverance-catch.timer) paused=
if systemctl --user -q is-active "${installed[@]}"; then paused=1; systemctl --user stop "${installed[@]}"; fi
trap 'kill "$panel" 2>/dev/null || true; [[ -z $paused ]] || systemctl --user start "${installed[@]}"' EXIT
echo "Preview of $config
Enter shows or hides it, c and Enter opens the line for a thought, Ctrl+C ends it. Super+I is still the installed panel."
# Quickshell reloads on save and starts with the panel hidden, so open it after every load.
while read -r line; do
  [[ $line == *portal* ]] || echo "  $line"
  [[ $line != *"Configuration Loaded"* ]] || open
done <&"$log" &

# Answers new thoughts with this checkout's engine, as the installed service does.
while kill -0 "$panel" 2>/dev/null; do "$PERSEVERANCE_CATCH_CMD" answer || true; sleep 5; done &

while kill -0 "$panel" 2>/dev/null; do
  if read -r -t 1 typed; then if [[ $typed == c ]]; then call catchHere || true; else call toggle || true; fi
  elif (( $? <= 128 )); then break  # end of input, not the timeout
  fi
done

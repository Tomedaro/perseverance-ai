#!/usr/bin/env bash
# The check between edits, and the one before a commit (change 0025).
#   quick.sh [SECTION…]   tests that use a changed file, and these sections of the panel check;
#                         without a section, all of them if the panel changed
#   quick.sh --all        the whole gate and the whole panel check
# Pictures land in /tmp/perseverance-panel.
set -uo pipefail
cd "$(dirname "$0")/.."
out=/tmp/perseverance-panel
log=$(mktemp); trap 'rm -f "$log"' EXIT
began=$SECONDS bad=0
if [[ ${1:-} == --all ]]; then
  nix develop -c bash dev/check.sh >"$log" 2>&1 & tests=$!
  bash dev/panel-check.sh "$out" 2>&1 | grep -v 'is dirty' || bad=1
  if wait "$tests"; then tail -1 "$log"; else bad=1; grep -E -A 25 '^FAIL|^Traceback|\[fail\]' "$log" | head -60; fi
else
  qml=true; [[ -z $(git status --porcelain -uall -- quickshell) ]] || qml="bash dev/check-qml.sh"
  nix develop -c bash -c "$qml && python3 dev/run_tests.py --changed" >"$log" 2>&1 & tests=$!
  [[ -z $(git status --porcelain -uall -- quickshell tests/panel dev/panel-check.sh) ]] || (( $# )) || set -- states walk between tasks tired listen catch field attic goals talk direction past resume coach prepare aloud pause phone
  if (( $# )); then bash dev/panel-check.sh "$out" "$@" 2>&1 | grep -v 'is dirty' || bad=1; fi
  wait "$tests" || bad=1
  grep -v 'is dirty' "$log"
fi
if ((bad)); then said=FAILED; elif grep -q '^NOTHING CHECKS' "$log"; then said="passed, but see NOTHING CHECKS above"; else said="all good"; fi
echo "$said in $((SECONDS - began))s"
exit "$bad"

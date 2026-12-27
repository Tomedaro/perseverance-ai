#!/usr/bin/env bash
# The check between edits, and the one before a commit (change 0025).
#   quick.sh [SECTION…]   tests that use a changed Python file, and these sections of the panel check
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
  nix develop -c python3 dev/run_tests.py --changed >"$log" 2>&1 & tests=$!
  if (( $# )); then bash dev/panel-check.sh "$out" "$@" 2>&1 | grep -v 'is dirty' || bad=1; fi
  wait "$tests" || bad=1
  grep -v 'is dirty' "$log"
fi
echo "$( ((bad)) && echo FAILED || echo "all good" ) in $((SECONDS - began))s"
exit "$bad"

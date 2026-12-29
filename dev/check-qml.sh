#!/usr/bin/env bash
# Qt's own checker over the panel: unknown properties, two things with one id, unused imports. Quickshell reports most of
# these only when the line runs, or not at all.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d); trap 'rm -r -- "$tmp"' EXIT
cp "$root"/quickshell/home/*.qml "$tmp"
cd "$tmp"
# Quickshell finds the files of a folder by itself; the checker wants them listed.
{ echo "module home"
  for file in [A-Z]*.qml; do echo "$(grep -q '^pragma Singleton' "$file" && echo 'singleton ')${file%.qml} 1.0 $file"; done; } >qmldir
# Full paths: with relative ones it takes the singleton for undeclared. Off: a rule about style, and what stumbles over Quickshell's PanelWindow, which has no description.
found=$($QMLLINT --unqualified disable --uncreatable-type disable --unused-imports warning "$tmp"/*.qml 2>&1 \
  | grep -E '\]$' | grep -vE 'property "(left|right|top|bottom)"' || true)
[[ -z $found ]] || { head -30 <<<"$found"; echo "[fail] the QML checker found something"; exit 1; }
echo "[ok] QML checker"
python3 "$root/dev/check-names.py" "$root/quickshell/home"

#!/usr/bin/env bash
# Has Mozilla sign the add-on for Fennec and puts it into the vault, from where the phone gets it. The user runs this: it
# uploads the add-on to his Mozilla account, unlisted. The key is asked for each time and not kept.
set -euo pipefail
if [[ -z ${SIGN_IN_NIX:-} ]]; then SIGN_IN_NIX=1 exec nix shell nixpkgs#web-ext -c bash "$0" "$@"; fi
here=$(cd "$(dirname "$0")" && pwd)
to=${1:-$HOME/Sync/Perseverance.Gu/Workshop/Phone setup}
[[ -d $to ]] || { echo "There is no folder $to" >&2; exit 1; }
echo "The two values are on https://addons.mozilla.org/developers/addon/api/key/"
read -rp "JWT issuer: " WEB_EXT_API_KEY
read -rsp "JWT secret (stays hidden): " WEB_EXT_API_SECRET; echo
export WEB_EXT_API_KEY WEB_EXT_API_SECRET
made=$(mktemp -d); trap 'rm -r -- "$made"' EXIT
web-ext sign --source-dir "$here/fennec" --artifacts-dir "$made" --channel unlisted
cp "$made"/*.xpi "$to/PerseverancePause.xpi"
echo "Signed: $to/PerseverancePause.xpi"

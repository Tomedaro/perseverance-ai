#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! command -v bwrap >/dev/null 2>&1; then
  echo 'bubblewrap is required; run: nix develop -c bash dev/check.sh' >&2
  exit 2
fi

# Only this checkout is exposed from the user's home. The suite cannot write
# source, contact live services, access the vault, or change desktop state.
exec bwrap \
  --die-with-parent --new-session --unshare-pid --unshare-net \
  --ro-bind / / \
  --proc /proc --dev /dev \
  --tmpfs /tmp --tmpfs /home --tmpfs /run --tmpfs /var \
  --ro-bind "$PROJECT_ROOT" "$PROJECT_ROOT" \
  --chdir "$PROJECT_ROOT" \
  --clearenv \
  --setenv PATH "$PATH" \
  --setenv HOME /tmp/home \
  --setenv TMPDIR /tmp \
  --setenv XDG_STATE_HOME /tmp/state \
  --setenv XDG_CACHE_HOME /tmp/cache \
  --setenv XDG_CONFIG_HOME /tmp/config \
  --setenv XDG_DATA_HOME /tmp/data \
  --setenv XDG_RUNTIME_DIR /tmp/runtime \
  --setenv PYTHONDONTWRITEBYTECODE 1 \
  --setenv PYTHONUTF8 1 \
  --setenv PYTHONTZPATH "" \
  --setenv GIT_OPTIONAL_LOCKS 0 \
  --setenv GIT_CONFIG_NOSYSTEM 1 \
  --setenv GIT_CONFIG_GLOBAL /dev/null \
  --setenv LC_ALL C \
  bash -c '
    set -euo pipefail
    mkdir -p "$HOME" "$XDG_RUNTIME_DIR"
    chmod 700 "$XDG_RUNTIME_DIR"
    # Beside each other: the first is mostly waiting for the reader, the second mostly computing. The full
    # task-initiation suite includes the fast one.
    bash dev/run-task-initiation-tests.sh --full >"$TMPDIR/full.log" 2>&1 & full=$!
    bash dev/run-smoke.sh || { wait "$full" || cat "$TMPDIR/full.log"; exit 1; }
    wait "$full" || { cat "$TMPDIR/full.log"; exit 1; }
    tail -4 "$TMPDIR/full.log"
    echo "Standalone offline verification: PASS"
  '

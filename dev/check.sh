#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! command -v bwrap >/dev/null 2>&1; then
  echo 'bubblewrap is required; run: nix develop -c bash dev/check.sh' >&2
  exit 2
fi

# Only this checkout is exposed from the user's home. The suite cannot write
# source, contact live services, access the vault, or change desktop state.
git_dir=$(git -C "$PROJECT_ROOT" rev-parse --path-format=absolute --git-common-dir)  # elsewhere in a worktree
exec bwrap \
  --die-with-parent --new-session --unshare-pid --unshare-net \
  --ro-bind / / \
  --proc /proc --dev /dev \
  --tmpfs /tmp --tmpfs /home --tmpfs /run --tmpfs /var \
  --ro-bind "$PROJECT_ROOT" "$PROJECT_ROOT" \
  --ro-bind "$git_dir" "$git_dir" \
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
  --setenv GI_TYPELIB_PATH "$GI_TYPELIB_PATH" --setenv QMLLINT "$QMLLINT" \
  --setenv GIT_OPTIONAL_LOCKS 0 \
  --setenv GIT_CONFIG_NOSYSTEM 1 \
  --setenv GIT_CONFIG_GLOBAL /dev/null \
  --setenv LC_ALL C \
  bash -c '
    set -euo pipefail
    mkdir -p "$HOME" "$XDG_RUNTIME_DIR"
    chmod 700 "$XDG_RUNTIME_DIR"
    python3 dev/run_tests.py tests/*_smoke.py
    git diff --check
    bash dev/check-links.sh
    bash dev/check-qml.sh
    # Scripts are often run without being read first, so new ones may not hold these.
    if git diff HEAD -- . ":!dev/check.sh" | grep -nE "^\+.*(rm -rf|(curl|wget) .*\| *(ba)?sh|chmod -R 777|sudo |mkfs)"; then
      echo "[fail] a new line holds a dangerous command"; exit 1
    fi
    echo "Standalone offline verification: PASS"
  '

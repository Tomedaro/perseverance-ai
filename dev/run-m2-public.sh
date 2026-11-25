#!/usr/bin/env bash
# M2 Public Acceptance Suite Runner
#
# Runs the strict public-test quality check and the manifest-backed acceptance
# gate. Both commands run even when the first one fails, so the final report is
# complete.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

export PYTHONPATH="$PROJECT_ROOT/python:$PROJECT_ROOT/tests"
export PYTHONDONTWRITEBYTECODE=1
export PYTEST_ADDOPTS="${PYTEST_ADDOPTS:-} -p no:cacheprovider"

echo "=== M2 Public Acceptance Suite ==="
echo "Project: $PROJECT_ROOT"
echo

quality_exit=0
acceptance_exit=0

echo "--- Test Quality Gate ---"
python3 "$SCRIPT_DIR/m2_test_quality.py" || quality_exit=$?
echo

echo "--- Acceptance Gate ---"
python3 "$SCRIPT_DIR/m2_acceptance_gate.py" "$@" || acceptance_exit=$?
echo

if [[ $quality_exit -eq 0 && $acceptance_exit -eq 0 ]]; then
    echo "=== ALL PASSED ==="
    exit 0
fi

if [[ $quality_exit -ne 0 ]]; then
    echo "*** Quality gate FAILED (exit=$quality_exit) ***"
fi
if [[ $acceptance_exit -ne 0 ]]; then
    echo "*** Acceptance gate FAILED (exit=$acceptance_exit) ***"
fi
exit 1

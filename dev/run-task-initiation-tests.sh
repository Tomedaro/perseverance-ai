#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(git -C "$PROJECT_ROOT" rev-parse --show-toplevel)"
EXPECTED_PROJECT_ROOT="$REPO_ROOT/modules/programs/ai"

if [[ "$(realpath "$PROJECT_ROOT")" != "$(realpath "$EXPECTED_PROJECT_ROOT")" ]]; then
    echo "ERROR: expected project at $EXPECTED_PROJECT_ROOT, found $PROJECT_ROOT" >&2
    exit 2
fi

cd "$PROJECT_ROOT"
export PYTHONPATH="$PROJECT_ROOT/python:$PROJECT_ROOT/tests${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1

MODE="${1:---fast}"
COMPILE_DIR="$(mktemp -d)"
trap 'rm -r -- "$COMPILE_DIR"' EXIT

py_compile_check() {
    local path="$1"
    echo "python3 -m py_compile $path (temporary output)"
    python3 - "$path" "$COMPILE_DIR" <<'PY_COMPILE'
import hashlib
import py_compile
import sys
from pathlib import Path

source = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
name = hashlib.sha256(str(source).encode("utf-8")).hexdigest() + ".pyc"
py_compile.compile(str(source), cfile=str(out_dir / name), doraise=True)
PY_COMPILE
}

run_script_test() {
    local path="$1"
    echo "PYTHONPATH=$PYTHONPATH python3 $path"
    python3 "$path"
}

require_python_module() {
    local module="$1"
    local install_hint="$2"
    if ! python3 -c "import ${module}" >/dev/null 2>&1; then
        echo "ERROR: Python module '${module}' is required for --full." >&2
        echo "Hint: ${install_hint}" >&2
        exit 3
    fi
}

fast_mode() {
    local production_dir="$PROJECT_ROOT/python/ai_system"
    local tests_dir="$PROJECT_ROOT/tests"

    py_compile_check "$production_dir/task_initiation_errors.py"
    py_compile_check "$production_dir/task_initiation_codec.py"
    py_compile_check "$production_dir/task_initiation_contracts.py"
    py_compile_check "$production_dir/task_initiation_reducer.py"
    py_compile_check "$production_dir/task_initiation_schema.py"
    py_compile_check "$production_dir/task_initiation_private.py"
    py_compile_check "$production_dir/task_initiation_store.py"
    py_compile_check "$production_dir/task_initiation_kernel.py"
    py_compile_check "$production_dir/task_initiation_cli.py"
    py_compile_check "$production_dir/task_initiation_baseline.py"
    py_compile_check "$tests_dir/task_initiation_test_support.py"
    py_compile_check "$tests_dir/task_initiation_errors_smoke.py"
    py_compile_check "$tests_dir/task_initiation_codec_smoke.py"
    py_compile_check "$tests_dir/task_initiation_reducer_smoke.py"
    py_compile_check "$tests_dir/task_initiation_domain_smoke.py"
    py_compile_check "$tests_dir/task_initiation_schema_signature_smoke.py"
    py_compile_check "$tests_dir/task_initiation_dependency_smoke.py"
    py_compile_check "$tests_dir/task_initiation_tasker_operational_smoke.py"
    py_compile_check "$tests_dir/task_initiation_baseline_smoke.py"

    run_script_test "$tests_dir/task_initiation_errors_smoke.py"
    run_script_test "$tests_dir/task_initiation_codec_smoke.py"
    run_script_test "$tests_dir/task_initiation_reducer_smoke.py"
    run_script_test "$tests_dir/task_initiation_domain_smoke.py"
    run_script_test "$tests_dir/task_initiation_schema_signature_smoke.py"
    run_script_test "$tests_dir/task_initiation_dependency_smoke.py"
    run_script_test "$tests_dir/task_initiation_tasker_operational_smoke.py"
    run_script_test "$tests_dir/task_initiation_baseline_smoke.py"
}

full_mode() {
    require_python_module pytest \
        "run inside: nix-shell -p 'python3.withPackages (ps: with ps; [ pytest hypothesis ])'"

    require_python_module hypothesis \
        "run inside: nix-shell -p 'python3.withPackages (ps: with ps; [ pytest hypothesis ])'"

    fast_mode

    local tests_dir="$PROJECT_ROOT/tests"

    py_compile_check "$tests_dir/task_initiation_kernel_smoke.py"
    py_compile_check "$tests_dir/task_initiation_acceptance_smoke.py"
    py_compile_check "$tests_dir/task_initiation_integrity_smoke.py"
    py_compile_check "$tests_dir/task_initiation_state_machine_smoke.py"

    run_script_test "$tests_dir/task_initiation_kernel_smoke.py"
    run_script_test "$tests_dir/task_initiation_acceptance_smoke.py"
    run_script_test "$tests_dir/task_initiation_integrity_smoke.py"

    echo "bash $PROJECT_ROOT/dev/run-m2-public.sh"
    bash "$PROJECT_ROOT/dev/run-m2-public.sh"

    run_script_test "$tests_dir/task_initiation_state_machine_smoke.py"

    echo "bash $PROJECT_ROOT/dev/llm/check-ai-docs.sh"
    bash "$PROJECT_ROOT/dev/llm/check-ai-docs.sh"

    echo "bash $PROJECT_ROOT/dev/llm/check-llm-patch.sh"
    bash "$PROJECT_ROOT/dev/llm/check-llm-patch.sh"

    echo "git -C $REPO_ROOT diff --check -- modules/programs/ai"
    git -C "$REPO_ROOT" diff --check -- modules/programs/ai
}

case "$MODE" in
    --fast)
        fast_mode
        ;;
    --full)
        full_mode
        ;;
    *)
        echo "Usage: $0 [--fast|--full]" >&2
        exit 2
        ;;
esac

#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
export PYTHONPATH="$PROJECT_ROOT/python:$PROJECT_ROOT/tests"
export PYTHONDONTWRITEBYTECODE=1
export NO_COLOR=1

echo "===== Python syntax: all project scripts/tests ====="
mapfile -t py_files < <(
  find . -type d \( -name .git -o -name .direnv -o -name .venv -o -name __pycache__ \) -prune -o \
    -type f -name '*.py' -print | sort
)
if [[ "${#py_files[@]}" -eq 0 ]]; then
  echo "No Python files found" >&2
  exit 1
fi
python3 - "${py_files[@]}" <<'PY_COMPILE'
import sys
from pathlib import Path

for filename in sys.argv[1:]:
    source = Path(filename)
    compile(source.read_bytes(), str(source), "exec")
print(f"Compiled {len(sys.argv) - 1} Python sources without writing bytecode")
PY_COMPILE

tests=(
  tests/phone_bridge_smoke.py
  tests/phone_catch_smoke.py
  tests/catch_smoke.py
  tests/task_initiation_bridge_smoke.py
  tests/task_initiation_tasker_project_smoke.py
  tests/task_initiation_tasker_operational_smoke.py
  tests/task_initiation_baseline_smoke.py
  tests/action_bridge_smoke.py
  tests/anki_bridge_smoke.py
  tests/dialog_bridge_smoke.py
  tests/session_manager_smoke.py
  tests/coach_daemon_smoke.py
  tests/agent_context_smoke.py
  tests/agent_context_hub_smoke.py
  tests/current_situation_smoke.py
  tests/tasknotes_intent_smoke.py
  tests/tasknotes_reader_smoke.py
  tests/activitywatch_observation_smoke.py
  tests/planning_smoke.py
  tests/reminders_smoke.py
  tests/today_smoke.py
  tests/home_smoke.py
  tests/day_smoke.py
  tests/listen_smoke.py
  tests/interaction_lifecycle_smoke.py
  tests/interaction_surface_smoke.py
  tests/interaction_projection_smoke.py
  tests/obsidian_interaction_smoke.py
  tests/obsidian_contracts_smoke.py
  tests/obsidian_context_smoke.py
  tests/obsidian_ingress_smoke.py
  tests/obsidian_intent_planner_smoke.py
  tests/llm_proposal_contract_smoke.py
  tests/obsidian_proposal_action_smoke.py
  tests/obsidian_approval_bridge_smoke.py
  tests/obsidian_queue_smoke.py
  tests/tasknotes_apply_validator_smoke.py
  tests/obsidian_task_draft_smoke.py
  tests/obsidian_agent_loop_smoke.py
  tests/planner_outputs_smoke.py
  tests/proposal_gate_smoke.py
  tests/recovery_proposals_smoke.py
  tests/recovery_smoke.py
  tests/interventions_smoke.py
  tests/intervention_outcomes_smoke.py
  tests/intervention_outcomes_reporter_smoke.py
)

echo
echo "===== smoke tests ====="
for test_file in "${tests[@]}"; do
  echo
  echo "===== $test_file ====="
  test -f "$test_file"
  python3 "$test_file"
done

echo
echo "===== task-initiation fast suite ====="
bash dev/run-task-initiation-tests.sh --fast

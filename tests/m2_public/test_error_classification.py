"""M2 error classification acceptance tests (X01-X08).

Tests that CLI exit codes are exact for each public classification:
- 2: malformed CLI/input/contract data
- 3: KernelNotFoundError
- 4: KernelRefusalError
- 5: KernelCorruptionError
- 6: KernelBusyError
- 7: KernelStorageError
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any


from m2_support import (
    REV_FIXTURE,
    make_response,
    make_stuck,
)

# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------


def _cli_path() -> list[str]:
    py_path = str(
        Path(__file__).resolve().parent.parent.parent / "python"
    )
    return [sys.executable, "-m", "ai_system.task_initiation_cli"]


def _run_cli(state_dir: Path, *args: str, **env: Any) -> subprocess.CompletedProcess:
    cmd = _cli_path() + ["--state-dir", str(state_dir)] + list(args)
    env_dict = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent.parent / "python"), **env}
    return subprocess.run(cmd, capture_output=True, text=True, cwd=env_dict["PYTHONPATH"], env=env_dict)


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, sort_keys=True))


def _init_state(temp_state_dir: Path) -> None:
    """Initialize a kernel state directory via CLI."""
    r = _run_cli(temp_state_dir, "init")
    assert r.returncode == 0, f"init failed: {r.stderr}"

def _ingest_stuck(
    temp_state_dir: Path,
    stuck: dict[str, Any],
    resolution_tasks: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """Ingest a stuck event via CLI, return parsed result.

    Patches occurred_at_epoch to a fresh timestamp so the CLI (which uses
    wall-clock) does not reject the event as expired.
    """
    sf = temp_state_dir / "stuck.json"
    rf = temp_state_dir / "res.json"
    fresh_stuck = dict(stuck)
    fresh_stuck["occurred_at_epoch"] = int(time.time()) - 10
    _write_json(sf, fresh_stuck)
    _write_json(rf, {"tasks": resolution_tasks})
    r = _run_cli(
        temp_state_dir,
        "ingest-stuck",
        "--input", str(sf),
        "--resolution-input", str(rf),
    )
    assert r.returncode == 0, f"ingest failed: {r.stderr}"
    return json.loads(r.stdout)

# ===========================================================================
# X01: KernelCorruptionError → exit code 5
# ===========================================================================


def test_M2_X01_corruption_exit_code(temp_state_dir: Any) -> None:
    """Corrupted database results in exit code 5."""
    _init_state(temp_state_dir)
    res = {
        "Tasks/test.md": {"label": "X01", "revision": REV_FIXTURE},
    }
    stuck = make_stuck()
    result = _ingest_stuck(temp_state_dir, stuck, res)
    eid = result["result"]["event_id"]

    # Corrupt the database
    import sqlite3 as sqlite3_module
    conn = sqlite3_module.connect(str(temp_state_dir / "kernel.sqlite3"))
    conn.execute("DROP INDEX interactions_active_deadline_idx")
    conn.commit()
    conn.close()

    # check-database should return exit code 5
    r = _run_cli(temp_state_dir, "check-db")
    assert r.returncode == 5, f"expected 5, got {r.returncode}: {r.stderr}"

    # show should also return exit code 5
    r2 = _run_cli(temp_state_dir, "show", eid)
    assert r2.returncode == 5, f"expected 5, got {r2.returncode}: {r2.stderr}"


# ===========================================================================
# X02: KernelBusyError → exit code 6
# ===========================================================================


def test_M2_X02_busy_exit_code(temp_state_dir: Any) -> None:
    """A real SQLite writer lock is classified exactly as exit code 6."""
    _init_state(temp_state_dir)
    res = {
        "Tasks/test.md": {"label": "X02", "revision": REV_FIXTURE},
    }
    stuck = make_stuck()
    ingest_result = _ingest_stuck(temp_state_dir, stuck, res)
    event_id = ingest_result["result"]["event_id"]

    show_r = _run_cli(temp_state_dir, "--include-sensitive", "show", event_id)
    assert show_r.returncode == 0, show_r.stderr
    card = json.loads(show_r.stdout)["aggregate"]["revisions"][-1]["card"]

    response_file = temp_state_dir / "resp.json"
    resolution_file = temp_state_dir / "respond-res.json"
    _write_json(response_file, make_response(card, "start"))
    _write_json(resolution_file, {"tasks": res})

    import sqlite3

    lock_conn = sqlite3.connect(
        str(temp_state_dir / "kernel.sqlite3"),
        timeout=0,
        isolation_level=None,
    )
    try:
        lock_conn.execute("PRAGMA busy_timeout = 0")
        lock_conn.execute("BEGIN IMMEDIATE")
        assert lock_conn.in_transaction, "test failed to establish writer lock"

        result = _run_cli(
            temp_state_dir,
            "respond",
            "--input", str(response_file),
            "--resolution-input", str(resolution_file),
        )
    finally:
        if lock_conn.in_transaction:
            lock_conn.rollback()
        lock_conn.close()

    assert result.returncode == 6, (
        f"expected busy exit 6, got {result.returncode}: {result.stderr}"
    )
    assert json.loads(result.stderr) == {"ok": False, "error": "database locked"}


# ===========================================================================
# X03: KernelStorageError → exit code 7
# ===========================================================================


def test_M2_X03_storage_exit_code(temp_state_dir: Any) -> None:
    """An uninitialized state directory is classified exactly as storage exit 7."""
    result = _run_cli(temp_state_dir, "check-db")
    assert result.returncode == 7, (
        f"expected storage exit 7, got {result.returncode}: {result.stderr}"
    )
    assert json.loads(result.stderr) == {"ok": False, "error": "storage error"}


# ===========================================================================
# X04: Invalid input → exit code 2
# ===========================================================================


def test_M2_X04_invalid_input_exit_code(temp_state_dir: Any) -> None:
    """Invalid JSON input results in exit code 2."""
    _init_state(temp_state_dir)

    # Write invalid JSON
    bad_file = temp_state_dir / "bad.json"
    bad_file.write_text("{not json}")

    r = _run_cli(temp_state_dir, "ingest-stuck", "--input", str(bad_file))
    assert r.returncode == 2, f"expected 2, got {r.returncode}"


# ===========================================================================
# X05: KernelNotFoundError → exit code 3
# ===========================================================================


def test_M2_X05_not_found_exit_code(temp_state_dir: Any) -> None:
    """Unknown event_id results in exit code 3."""
    _init_state(temp_state_dir)

    r = _run_cli(temp_state_dir, "show", str(uuid.uuid4()))
    assert r.returncode == 3, f"expected 3, got {r.returncode}"


# ===========================================================================
# X06: KernelRefusalError via CLI → exit code 4
# ===========================================================================


def test_M2_X06_refusal_exit_code(temp_state_dir: Any) -> None:
    """Refusal (e.g. conflicting Stuck) results in exit code 4."""
    _init_state(temp_state_dir)
    res = {
        "Tasks/test.md": {"label": "X06", "revision": REV_FIXTURE},
    }
    stuck = make_stuck()
    result = _ingest_stuck(temp_state_dir, stuck, res)

    # Re-ingest with different payload → refusal
    sf = temp_state_dir / "stuck2.json"
    rf = temp_state_dir / "res2.json"
    _write_json(sf, make_stuck(event_id=stuck["event_id"], task_description="changed"))
    _write_json(rf, {"tasks": res})
    r = _run_cli(
        temp_state_dir,
        "ingest-stuck",
        "--input", str(sf),
        "--resolution-input", str(rf),
    )
    assert r.returncode == 4, f"expected 4, got {r.returncode}: {r.stderr}"


# ===========================================================================
# X07: Relative path → exit code 2
# ===========================================================================


def test_M2_X07_relative_path_exit_code() -> None:
    """Relative state directory results in exit code 2."""
    r = subprocess.run(
        _cli_path() + ["--state-dir", "relative/path", "init"],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parent.parent.parent / "python"),
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent.parent / "python")},
    )
    assert r.returncode == 2, f"expected 2, got {r.returncode}"


# ===========================================================================
# X08: Explicit unresolved task reference → exit code 4
# ===========================================================================


def test_M2_X08_explicit_unresolved_task_exit_code(temp_state_dir: Any) -> None:
    """An explicit task reference without a resolver is refused with exit 4."""
    _init_state(temp_state_dir)
    sf = temp_state_dir / "stuck.json"
    fresh_stuck = make_stuck()
    fresh_stuck["occurred_at_epoch"] = int(time.time()) - 10
    _write_json(sf, fresh_stuck)

    # The event has an explicit task_ref; omit its resolver intentionally.
    r = _run_cli(temp_state_dir, "ingest-stuck", "--input", str(sf))
    assert r.returncode == 4, f"expected 4, got {r.returncode}: {r.stderr}"

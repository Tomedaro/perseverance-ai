#!/usr/bin/env python3
"""Validate and run the canonical M2 public acceptance manifest.

The gate verifies that every node ID declared in ``docs/M2_ACCEPTANCE.json``
exists, reports undeclared collected tests, and runs the declared suite in one
pytest process.  Running one process keeps the gate fast and avoids turning the
acceptance manifest into another orchestration framework.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _pytest_env() -> dict[str, str]:
    root = _project_root()
    existing = os.environ.get("PYTHONPATH", "")
    entries = [str(root / "python"), str(root / "tests")]
    if existing:
        entries.append(existing)
    return {**os.environ, "PYTHONPATH": os.pathsep.join(entries)}


def _load_manifest() -> dict[str, Any]:
    path = _project_root() / "docs" / "M2_ACCEPTANCE.json"
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _run_pytest(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", *args],
        capture_output=True,
        text=True,
        cwd=_project_root(),
        env=_pytest_env(),
        check=False,
    )


def _collect_nodeids() -> set[str]:
    result = _run_pytest(["--collect-only", "-q", "tests/m2_public/"])
    if result.returncode != 0:
        print("ERROR: pytest collection failed", file=sys.stderr)
        if result.stdout:
            print(result.stdout, file=sys.stderr, end="")
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        raise SystemExit(result.returncode)

    nodeids: set[str] = set()
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if line.startswith("tests/") and "::" in line:
            nodeids.add(line)
    return nodeids


def _declared_nodeids(manifest: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    if manifest.get("schema_version") != "m2_acceptance.v1":
        raise ValueError(
            f"unsupported manifest schema version: {manifest.get('schema_version')!r}"
        )

    criteria = manifest.get("criteria")
    if not isinstance(criteria, dict) or not criteria:
        raise ValueError("manifest has no criteria")

    declared: list[str] = []
    for criterion_id, criterion in criteria.items():
        if not isinstance(criterion, dict):
            raise ValueError(f"criterion {criterion_id} must be an object")
        nodeids = criterion.get("nodeids")
        if not isinstance(nodeids, list) or not nodeids:
            raise ValueError(f"criterion {criterion_id} has no nodeids")
        for nodeid in nodeids:
            if not isinstance(nodeid, str) or not nodeid:
                raise ValueError(f"criterion {criterion_id} has an invalid nodeid")
            declared.append(nodeid)

    if len(declared) != len(set(declared)):
        raise ValueError("manifest contains duplicate nodeids")
    return criteria, declared


def _write_results(
    path: Path,
    *,
    declared: list[str],
    returncode: int,
    output_hash: str,
) -> None:
    payload = {
        "schema_version": "m2_acceptance_results.v1",
        "declared_nodeids": declared,
        "exit_code": returncode,
        "passed": returncode == 0,
        "output_sha256": output_hash,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Results written to: {path}")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="run pytest with verbose output")
    parser.add_argument(
        "--results-file",
        type=Path,
        help="optionally write a machine-readable result file",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        manifest = _load_manifest()
        criteria, declared = _declared_nodeids(manifest)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    actual = _collect_nodeids()
    declared_set = set(declared)
    missing = declared_set - actual
    extra = actual - declared_set

    print(f"Manifest: {len(criteria)} criteria, {len(declared)} unique nodeids")
    print(f"Collected: {len(actual)} nodeids from pytest")

    if missing:
        print(f"\nERROR: {len(missing)} declared nodeids not found:")
        for nodeid in sorted(missing):
            print(f"  - {nodeid}")
        return 1

    if extra:
        print(f"\nWARNING: {len(extra)} collected nodeids are absent from the manifest:")
        for nodeid in sorted(extra):
            print(f"  - {nodeid}")

    pytest_args = ["-vv" if args.verbose else "-q", *declared]
    result = _run_pytest(pytest_args)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")

    output_hash = hashlib.sha256(
        result.stdout.encode("utf-8") + result.stderr.encode("utf-8")
    ).hexdigest()
    print(f"Acceptance output SHA-256: {output_hash}")

    if args.results_file is not None:
        output_path = args.results_file
        if not output_path.is_absolute():
            output_path = _project_root() / output_path
        _write_results(
            output_path,
            declared=declared,
            returncode=result.returncode,
            output_hash=output_hash,
        )

    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

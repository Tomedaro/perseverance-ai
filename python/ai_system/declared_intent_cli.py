"""Explicit read-only Phase 1 entry point; never starts a service or changes tasks."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from .current_situation import build_current_situation, build_current_situation_from_ai_dir
from .tasknotes_intent import normalize_tasknotes
from .tasknotes_reader import TaskNotesReadPolicy, read_tasknotes_snapshot


def build_tasknotes_situation(
    vault: str | Path, *, as_of_epoch: int, timezone_name: str,
    ai_dir: str | Path | None = None,
    read_policy: TaskNotesReadPolicy = TaskNotesReadPolicy(),
) -> dict[str, Any]:
    snapshot = read_tasknotes_snapshot(vault, as_of_epoch=as_of_epoch,
                                       timezone_name=timezone_name, policy=read_policy)
    candidates, warnings = normalize_tasknotes(snapshot, as_of_epoch=as_of_epoch,
                                               timezone=timezone_name,
                                               max_candidates=read_policy.max_records)
    if ai_dir is None:
        situation = build_current_situation(as_of_epoch=as_of_epoch, plan_candidates=candidates)
    else:
        situation = build_current_situation_from_ai_dir(ai_dir, as_of_epoch=as_of_epoch,
                                                       plan_candidates=candidates)
    situation["warnings"] = sorted(set(situation["warnings"]) | set(warnings))
    situation["planning_source"] = {
        "source_version": snapshot.get("source_version", "unknown"),
        "complete": snapshot.get("complete") is True and not any(
            warning.startswith("tasknotes_incomplete") for warning in warnings
        ),
        "task_count": len(snapshot.get("tasks", [])) if isinstance(snapshot.get("tasks"), list) else 0,
        "timeblock_count": len(snapshot.get("timeblocks", [])) if isinstance(snapshot.get("timeblocks"), list) else 0,
        "candidate_count": len(candidates),
    }
    return situation


def main() -> int:
    parser = argparse.ArgumentParser(description="Read declared intent without changing the vault or tasks")
    parser.add_argument("--vault", required=True, type=Path)
    parser.add_argument("--timezone", required=True, help="Explicit IANA timezone, e.g. Europe/Berlin")
    parser.add_argument("--as-of", type=int, default=None, help="Evaluation Unix epoch; defaults to current time")
    parser.add_argument("--ai-dir", type=Path, help="Optional existing AI state directory for explicit active session")
    parser.add_argument("--max-records", type=int, default=256)
    parser.add_argument("--summary", action="store_true", help="Print only status/counts/warning codes, no task labels")
    args = parser.parse_args()
    try:
        policy = TaskNotesReadPolicy(max_records=args.max_records)
        situation = build_tasknotes_situation(args.vault,
            as_of_epoch=args.as_of if args.as_of is not None else int(time.time()),
            timezone_name=args.timezone, ai_dir=args.ai_dir, read_policy=policy)
    except ValueError as error:
        parser.error(str(error))
    if args.summary:
        output = {"as_of_epoch": situation["as_of_epoch"],
                  "resolution_status": situation["declared_intent"]["resolution_status"],
                  "freshness": situation["declared_intent"]["freshness"],
                  "planning_source": situation["planning_source"],
                  "warnings": situation["warnings"]}
    else:
        output = situation
    print(json.dumps(output, ensure_ascii=True, sort_keys=True, indent=2))
    return 0 if situation["planning_source"]["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
